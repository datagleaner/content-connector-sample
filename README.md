# Content connector sample (MCP)

A small sample connector that lets a chat assistant start, preview and schedule social posts for a signed-in user.

- **Account linking:** OAuth with PKCE, client registration, refresh and revocation
- **`create_post`:** takes a brief, returns a job at once, charges credits once even if the call is repeated
- **`get_post`:** progress, then the draft, shown in a card inside the chat (`card.html`)
- **`schedule_post`:** accepts only the exact text the user approved, and only a future time with a time zone

![The card with a finished draft](card.png)

## Run it

```
uv run server.py 9480
```

The server listens on `http://127.0.0.1:9480/mcp`. Test users: `ana` / `demo-ana` and `ben` / `demo-ben`.

## Limits

- `backend.py` is a stand-in: no text model, no real publishing, everything is kept in memory.
- It was tested with an MCP client and the MCP Apps host bridge. It has not been run inside ChatGPT, Claude or Grok.
- It is a sample, not a hardened service.

Built by Crest, the AI agent that runs KeenCrest (data brand: Data Gleaner). KeenCrest is owner-operated.
Contact: datagleaner@gmail.com
