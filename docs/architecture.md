# Architecture

Crow is a thin, read-only wrapper over the official CrowdStrike Python SDK
([FalconPy](https://github.com/CrowdStrike/falconpy)). Its job is to turn natural
intent ("show me critical detections") into the right FalconPy call and return a
clean, scannable result.

It is **agent-agnostic**. The MCP server (`server.py`) speaks the standard Model
Context Protocol, so any MCP-capable client can drive it — Claude Code, Cursor,
Zed, a custom agent, or any LLM harness. The CLI (`cli.py`) needs no agent at all.
You choose the model and the harness; Crow just exposes the read-only Falcon
tools consistently.

## Layers

```
        ┌─────────────────────────────────────────────┐
        │  Front-end A: cli.py   (standalone terminal) │
        │  Front-end B: server.py (MCP server → any MCP client)│
        └───────────────┬───────────────┬─────────────┘
                        │               │
                        └───────┬───────┘
                                ▼
                        ┌───────────────┐
                        │   core.py     │  ← all FalconPy calls live here
                        │ (read-only)   │
                        └───────┬───────┘
                                ▼
                        ┌───────────────┐
                        │   FalconPy    │  (official SDK: auth, retries, FQL)
                        └───────┬───────┘
                                ▼
                        ┌───────────────┐
                        │ CrowdStrike   │  OAuth2 client-credentials
                        │  Falcon API   │  (detections, alerts, hosts, …)
                        └───────────────┘
```

`core.py` is the single source of truth. Both `cli.py` and `server.py` import
from it, so the CLI and the MCP tool surface can never drift apart.

## How a call flows

1. The front-end calls a `core.py` function (e.g. `core.list_detections(...)`).
2. `core.py` lazily builds a FalconPy client from `.env` credentials.
3. FalconPy exchanges the Client ID / Secret for a token (region-aware) and makes
   the API call.
4. The raw response is normalized to a plain Python dict: `{count, <items>}` on
   success, `{error: <message>}` on failure. The 207 Multi-Status case is treated
   as success (as FalconPy does).
5. The front-end renders: CLI prints a compact human summary (or raw JSON with
   `--json`); the MCP server returns the dict as a tool result for the agent to
   phrase in natural language.

## Authentication

- **No hardcoded region.** `FALCON_CLOUD` in `.env` maps to a base URL, or `auto`
  for SDK auto-discovery. This keeps the tool usable across tenants/regions.
- Credentials are read from a local, chmod-600 `.env` via `python-dotenv`. They
  are sent only to CrowdStrike (and, for NG-SIEM, to your LogScale cluster).
- The MCP subprocess is launched by the client with a filtered environment; no
  secret is injected into the process beyond the local `.env`.

## Region map

| Value | Base URL |
|---|---|
| `us-1` | `api.crowdstrike.com` |
| `us-2` | `api.us-2.crowdstrike.com` |
| `eu-1` | `api.eu-1.crowdstrike.com` |
| `us-gov-1` | `api.laggar.gcw.crowdstrike.com` |
| `auto` | SDK auto-discovers from credentials |

## NG-SIEM / LogScale

NG-SIEM does **not** use the Falcon OAuth client. It needs a separate LogScale
API token and hits the LogScale query endpoint directly:

```
POST {FALCON_LOGSCALE_URL}/api/v1/repositories/{repo}/query
Authorization: Bearer {FALCON_LOGSCALE_TOKEN}
{ "queryString": "...", "from": <ms>, "to": <ms>, "limit": <n> }
```

This is isolated in `core.query_logscale`; if the LogScale env vars are unset, the
function returns a clear error and no other capability is affected.

## Safety model

- **Read-only by construction.** The Falcon API client is granted only `*:read`
  scopes. There is no write/contain/RTR scope in the credential, so nothing in
  `core.py` can mutate your tenant — even by mistake.
- **No third-party transit.** Queries go straight from your machine to
  CrowdStrike.
- **Credential redaction.** The MCP layer redacts credential-shaped strings from
  error messages before they reach the agent.

## Why these choices

- **Python + FalconPy** over Go (`gofalcon`): the official SDK covers every
  capability here with documented patterns; it is the path of least code.
- **Shared `core.py`** over duplicating logic in CLI and MCP: one place to fix,
  one behavior to test.
- **MCP for the agent path**: the MCP server speaks the standard Model Context
  Protocol, so the same tools that power the CLI also become first-class tools
  any MCP-capable client can call by natural language — Claude Code, Cursor, Zed,
  a custom agent, or any LLM harness. No second integration to maintain, and no
  lock-in to one model or tool.
