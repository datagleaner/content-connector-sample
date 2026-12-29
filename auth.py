# /// script
# dependencies = ["mcp==1.27.2", "starlette"]
# ///
import html
import secrets
import time

from mcp.server.auth.provider import AccessToken, AuthorizationCode, RefreshToken, construct_redirect_uri
from mcp.shared.auth import OAuthToken
from starlette.responses import HTMLResponse, RedirectResponse

SCOPE = "posts"


class UserToken(AccessToken):
    user: str


class UserCode(AuthorizationCode):
    user: str


class UserRefresh(RefreshToken):
    user: str
    resource: str | None = None


class Links:
    def __init__(self, base, resource, logins):
        self.base, self.resource, self.logins = base, resource, logins
        self.clients, self.pending, self.codes, self.access, self.refresh = {}, {}, {}, {}, {}

    async def get_client(self, client_id):
        return self.clients.get(client_id)

    async def register_client(self, info):
        self.clients[info.client_id] = info

    async def authorize(self, client, params):
        ticket = secrets.token_urlsafe(24)
        self.pending[ticket] = (client, params, time.time() + 600)
        return f"{self.base}/link?ticket={ticket}"

    async def link_page(self, request):
        form = await request.form() if request.method == "POST" else {}
        ticket = form.get("ticket") or request.query_params.get("ticket", "")
        client, params, until = self.pending.get(ticket, (None, None, 0))
        if until < time.time():
            return HTMLResponse("<p>This link has expired. Start again from the chat.</p>", 400)
        note = ""
        if request.method == "POST":
            user = form.get("user", "")
            if form.get("choice") == "no":
                del self.pending[ticket]
                return RedirectResponse(construct_redirect_uri(str(params.redirect_uri), error="access_denied", state=params.state), 302)
            if secrets.compare_digest(self.logins.get(user, secrets.token_hex(8)), form.get("password", "")):
                del self.pending[ticket]
                code = secrets.token_urlsafe(32)
                self.codes[code] = UserCode(code=code, scopes=[SCOPE], expires_at=time.time() + 300, client_id=client.client_id, user=user,
                                            code_challenge=params.code_challenge, redirect_uri=params.redirect_uri,
                                            redirect_uri_provided_explicitly=params.redirect_uri_provided_explicitly, resource=params.resource)
                return RedirectResponse(construct_redirect_uri(str(params.redirect_uri), code=code, state=params.state), 302)
            note = '<p role="alert">Wrong name or password.</p>'
        app = html.escape(client.client_name or "An app")
        return HTMLResponse(f'''<!doctype html><html lang="en"><title>Link your account</title><h1>Link your account</h1>
<p>{app} wants to create and schedule posts for you. Each new post costs credits.</p>{note}<form method="post"><input type="hidden" name="ticket" value="{html.escape(ticket)}">
<p><label>Name <input name="user" autocomplete="username"></label></p><p><label>Password <input name="password" type="password" autocomplete="current-password"></label></p>
<button name="choice" value="yes">Link account</button> <button name="choice" value="no">Cancel</button></form></html>''', 403 if note else 200,
                            {"X-Frame-Options": "DENY", "Cache-Control": "no-store"})

    async def load_authorization_code(self, client, code):
        return self.codes.get(code)

    def _issue(self, client, user, resource):
        a, r = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
        self.access[a] = UserToken(token=a, client_id=client.client_id, scopes=[SCOPE], expires_at=int(time.time()) + 3600, resource=resource, user=user)
        self.refresh[r] = UserRefresh(token=r, client_id=client.client_id, scopes=[SCOPE], user=user, resource=resource)
        return OAuthToken(access_token=a, token_type="Bearer", expires_in=3600, scope=SCOPE, refresh_token=r)

    async def exchange_authorization_code(self, client, code):
        del self.codes[code.code]
        return self._issue(client, code.user, code.resource)

    async def load_refresh_token(self, client, token):
        return self.refresh.get(token)

    async def exchange_refresh_token(self, client, token, scopes):
        del self.refresh[token.token]
        return self._issue(client, token.user, token.resource)

    async def load_access_token(self, token):
        found = self.access.get(token)
        if not found or found.expires_at < time.time() or (found.resource and found.resource.rstrip("/") != self.resource.rstrip("/")):
            return None
        return found

    async def revoke_token(self, token):
        self.access = {k: v for k, v in self.access.items() if (v.user, v.client_id) != (token.user, token.client_id)}
        self.refresh = {k: v for k, v in self.refresh.items() if (v.user, v.client_id) != (token.user, token.client_id)}
