# Credentials

CrowdStrike does **not** use a single API key. It uses OAuth2 *client credentials*:
a **Client ID** + **Client Secret** that Crow exchanges for a short-lived token.
You also need to know your **cloud region**.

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
   | `detections:read` | detections |
   | `alerts:read` | alerts |
   | `devices:read` | hosts / devices |
   | `incidents:read` | incidents |
   | `falconx-indicators:read` | IOC lookups |
   | `logs:read` | NG-SIEM / LogScale |

4. Save. Copy the **Client ID** and **Client Secret** — you will not see the
   secret again.
5. Note your **cloud region**: `us-1`, `us-2`, `eu-1`, or `us-gov-1`.

> Scope names do not always match the class name (e.g. `Hosts` needs
> `devices:read`). The table above is verified.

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
FALCON_CLOUD=us-1          # or us-2 / eu-1 / us-gov-1 / auto
```

`FALCON_CLOUD=auto` lets the SDK auto-discover the region (set it if you want a
universal, region-agnostic client).

## 3. NG-SIEM / LogScale token (optional)

NG-SIEM queries need a **separate LogScale API token**, not the OAuth client
above. In the Falcon console: **Settings → NG-SIEM → API tokens**, create a
token, and note your LogScale base URL. Add both to `.env`:

```
FALCON_LOGSCALE_URL=https://api.us-2.crowdstrike.com
FALCON_LOGSCALE_TOKEN=your-logscale-token
```

If you leave these blank, `crow logscale` returns a clear "not set" error and no
other command is affected.

## 4. Verify

```bash
./.venv/bin/python server.py --selftest
```

With credentials present, the last line flips from `Live auth ping: skipped` to
`Live auth ping: OK`.
