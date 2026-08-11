# Usage

All commands are read-only. Run from the project root with the venv entry script
`./.venv/bin/crow`, or `./.venv/bin/python cli.py`.

Global flags:

| Flag | Meaning |
|---|---|
| `--json` | Print the raw JSON payload (pipe to `jq`). |
| `--cloud <region>` | Override `FALCON_CLOUD` for this one call (`us-1`, `us-2`, `eu-1`, `us-gov-1`, `auto`). |

## detections

List detections.

```bash
crow detections                                  # severity >= 3, default sort
crow detections --severity-min 4                 # only High/Critical
crow detections --filter "status:'new'" --limit 10
crow detections --sort "created_timestamp|desc"
```

Flags: `--filter <FQL>`, `--severity-min <1-5>`, `-l/--limit <n>`, `--sort <field>`.

## detection

Get one detection by ID.

```bash
crow detection <detection_id>
```

## alerts

List alerts.

```bash
crow alerts --filter "severity:'High'" --limit 10
crow alerts --sort "created_timestamp|desc"
```

Flags: `--filter <FQL>`, `-l/--limit <n>`, `--sort <field>`.

## alert

Get one alert by ID.

```bash
crow alert <alert_id>
```

## hosts

List / search hosts (devices).

```bash
crow hosts --filter "hostname:'web*'"
crow hosts --filter "platform_name:'Windows'"
```

Flags: `--filter <FQL>`, `-l/--limit <n>`.

## host

Get a single host by hostname or device ID.

```bash
crow host --hostname web01
crow host --id 1234567890abcdef
```

Flags: `--hostname <name>`, `--id <device_id>`.

## incidents

List incidents.

```bash
crow incidents --filter "severity:'High'"
crow incidents --sort "modified_timestamp|desc"
```

Flags: `--filter <FQL>`, `-l/--limit <n>`, `--sort <field>`.

## incident

Get one incident by ID.

```bash
crow incident INC-123
```

## ioc

Look up an indicator of compromise via Falcon X Intel.

```bash
crow ioc 8.8.8.8 --type ip_address
crow ioc evil.example.com --type domain
crow ioc <sha256> --type sha256
```

Flags: `indicator` (positional), `--type` (default `ip_address`: `ip_address`,
`domain`, `md5`, `sha256`, ...).

## logscale

Run a LogScale / NG-SIEM query. Requires `FALCON_LOGSCALE_URL` and
`FALCON_LOGSCALE_TOKEN` in `.env` (a *LogScale* API token, not the Falcon OAuth
client).

```bash
crow logscale "#event_simpleName=ProcessRollup2"
crow logscale "event_simpleName=ProcessRollup2 | head(50)" --repo samples
```

Flags: `query` (positional), `--repo <name>` (default `samples`), `-l/--limit <n>`.
The query covers the last 24 hours by default.

## Piping with jq

```bash
# Just the detection IDs
crow detections --severity-min 4 --json | jq -r '.detections[].detection_id'

# Count of hosts on Windows
crow hosts --filter "platform_name:'Windows'" --json | jq '.count'
```

## Exit codes

- `0` — success.
- `1` — API/auth error (message printed to stderr).
- `2` — bad invocation (unknown subcommand/flags).
