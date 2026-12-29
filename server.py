# /// script
# dependencies = ["mcp==1.27.2", "pydantic", "starlette"]
# ///
import datetime as dt
import pathlib
import sys
from typing import Annotated, Literal

from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.server.auth.settings import AuthSettings, ClientRegistrationOptions, RevocationOptions
from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.exceptions import ToolError
from mcp.types import ToolAnnotations
from pydantic import Field

from auth import SCOPE, Links
from backend import COST, Backend, OutOfCredits

CARD = "ui://posts/card.html"
UI = {"ui": {"resourceUri": CARD}}
Text = Annotated[str, Field(min_length=3, max_length=2000)]


def build(port, backend=None):
    base = f"http://127.0.0.1:{port}"
    back = backend or Backend()
    links = Links(base, f"{base}/mcp", {"ana": "demo-ana", "ben": "demo-ben"})
    app = FastMCP("posts-sample", host="127.0.0.1", port=port, auth_server_provider=links, auth=AuthSettings(
        issuer_url=base, resource_server_url=f"{base}/mcp", required_scopes=[SCOPE], revocation_options=RevocationOptions(enabled=True),
        client_registration_options=ClientRegistrationOptions(enabled=True, valid_scopes=[SCOPE], default_scopes=[SCOPE])))
    app.custom_route("/link", ["GET", "POST"])(links.link_page)

    def user():
        return get_access_token().user

    def view(job):
        keys = ("id", "network", "state", "percent", "text", "error", "scheduled_for")
        return {**{k: job[k] for k in keys}, "credits_left": back.credits[job["user"]]}

    def own(job_id):
        job = back.get(user(), job_id)
        if not job:
            raise ToolError("No such job in this account.")
        return job

    @app.tool(meta=UI, annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=False, idempotentHint=True, openWorldHint=False), description="Start writing a post. Costs 3 credits. Returns a job at once; call get_post until state is ready or failed. Use a new request_key for each new post and the same key when repeating a call that got no answer.")
    async def create_post(brief: Text, network: Literal["instagram", "tiktok", "linkedin"], request_key: Annotated[str, Field(min_length=8, max_length=64)]) -> dict[str, object]:
        try:
            return view(back.start(user(), brief, network, request_key))
        except OutOfCredits:
            raise ToolError(f"Not enough credits: a post costs {COST}, you have {back.credits[user()]}. Top up in your account, then try again.") from None

    @app.tool(meta=UI, annotations=ToolAnnotations(readOnlyHint=True, openWorldHint=False), description="Read progress and, when ready, the draft.")
    async def get_post(job_id: str) -> dict[str, object]:
        return view(own(job_id))

    @app.tool(meta=UI, annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=True, idempotentHint=True, openWorldHint=True), description="Schedule a ready draft for publishing. Show the user the draft first. approved_text must be the exact draft the user approved; when needs a time zone.")
    async def schedule_post(job_id: str, when: dt.datetime, approved_text: str) -> dict[str, object]:
        job = own(job_id)
        if job["state"] != "ready":
            raise ToolError(f"The post is {job['state']}, not ready.")
        if approved_text != job["text"]:
            raise ToolError("The approved text differs from the draft. Show the current draft and ask again.")
        if when.tzinfo is None or when <= dt.datetime.now(dt.timezone.utc):
            raise ToolError("Give a future time with a time zone.")
        job["scheduled_for"] = when.isoformat()
        return view(job)

    @app.resource(CARD, mime_type="text/html;profile=mcp-app", meta={"ui": {"csp": {}, "prefersBorder": True}}, description="Progress and preview card.")
    def card():
        return (pathlib.Path(__file__).parent / "card.html").read_text(encoding="utf-8")

    return app


if __name__ == "__main__":
    build(int(sys.argv[1]) if len(sys.argv) > 1 else 9480).run(transport="streamable-http")
