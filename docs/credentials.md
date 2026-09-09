# Credentials

CrowdStrike does **not** use a single API key. It uses OAuth2 *client credentials*:
a **Client ID** + **Client Secret** that Crow exchanges for a short-lived token.
You also need your cloud **base URL**.

This tool is read-only, so you must create a client that is granted **only read
scopes**. That way the tool physically cannot change anything in your tenant.

## 1. Create a read-only API client

In the Falcon console:

1. Go to **API clients and keys** (Settings → API clients and keys, or API &
   Integrations).
2. **Create new API client**. Name it e.g. `crow-readonly`.
3. Assign **only** these scopes:

   | Scope | Used for |
   |---|---|
   | `alerts:read` | detections, alerts, and incidents (unified Alerts API) |
   | `devices:read` | hosts / devices |
   | `spotlight-vulnerabilities:read` | vulnerabilities |
   | `falconx-indicators:read` | IOC lookups |

4. Save. Copy the **Client ID** and **Client Secret** — you will not see the
   secret again.
5. Note your **cloud region** so you can set `BASE_URL` in `.env` (`us-1`,
   `us-2`, `eu-1`, or `us-gov-1`).

> Scope names do not always match the class name (e.g. `Hosts` needs
> `devices:read`). Detections and incidents are served from the unified
> **Alerts API** — CrowdStrike decommissioned the legacy `detects` and
> `incidents` endpoints, so they only need `alerts:read`.

## 2. Configure `.env`

```bash
cd ~/Development/Projects/Crow
cp .env.example .env
chmod 600 .env
```

Edit `.env`:

```
FALCON_CLIENT_ID=your-client-id
FALCON_CLIENT_SECRET=your-client-secret
BASE_URL=https://api.us-2.crowdstrike.com   # or your region's base URL
```

`BASE_URL` is the base URL for your Falcon cloud region (`us-1`, `us-2`,
`eu-1`, or `us-gov-1`).

## 3. Verify

```bash
./.venv/bin/python server.py --selftest
```

With credentials present, the last line flips from `Live auth ping: skipped` to
`Live auth ping: OK`.
