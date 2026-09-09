# Usage

All commands are read-only. Run from the project root with the venv entry script
`./.venv/bin/crow`, or `./.venv/bin/python cli.py`.

Global flags:

| Flag | Meaning |
|---|---|
| `--json` | Print the raw JSON payload (pipe to `jq`). Human output is pretty-printed by default. |
| `--base-url <url>` | Override `BASE_URL` for this one call (e.g. `https://api.us-2.crowdstrike.com`). |

By default Crow prints human-friendly rich output (tables for lists, labeled
detail cards for single records, color-coded by severity/status). Pass `--json`
for the raw machine-readable payload instead.

## detections

List detections (served from the unified Alerts API — the legacy `detects`
endpoint was decommissioned by CrowdStrike).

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

Flags: `--filter <FQL>`, `-l/--limit <n>`. Limits larger than the API page size
(e.g. 500) are automatically paginated.

## host

Get a single host by hostname or device ID.

```bash
crow host --hostname web01
crow host --id 1234567890abcdef
```

Flags: `--hostname <name>`, `--id <device_id>`.

If multiple devices share a hostname (e.g. re-imaged machines), `--hostname`
returns all of them with a disambiguation note — refine with `--id`.

## incidents

List incidents. The legacy Incidents API was removed by CrowdStrike (March
2026), so Crow synthesizes incidents by grouping related detection alerts that
share a control graph.

```bash
crow incidents
crow incidents --filter "status:'new'"
crow incidents --sort "updated_timestamp|desc"
```

Flags: `--filter <FQL>`, `-l/--limit <n>`, `--sort <field>`. Incident IDs may be
a control graph id (`ctg:...`), an aggregate id (`aggind:...`), or a composite
alert id.

## incident

Get one incident by ID.

```bash
crow incident ctg:...
crow incident aggind:...
```

## vulnerabilities

List Spotlight vulnerabilities (CVEs found on hosts).

```bash
crow vulnerabilities --severity CRITICAL
crow vulnerabilities --filter "status:'open'"
```

Flags: `--filter <FQL>`, `--severity <CRITICAL|HIGH|MEDIUM|LOW>`, `-l/--limit <n>`,
`--sort <field>` (default `updated_timestamp|desc`).

## vulnerability

Get one vulnerability by ID.

```bash
crow vulnerability <id>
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

## ask

Ask a natural-language question. Crow maps your question to the right
read-only function, runs it, then summarizes the result with a local LLM
(Ollama, `LFM2.5-2.6B` by default). If Ollama is down or unconfigured, Crow
falls back to the raw function results with a notice.

```bash
crow ask "critical detections"                    # function+args, then a narrative
crow ask "critical detections" --json             # structured: function, args, result, narrative
crow ask "which hosts are online" --model qwen2.5:7b
crow ask "show incidents from last week" --ollama-url http://localhost:11434
```

Flags: `--model <name>` (override `OLLAMA_MODEL`), `--ollama-url <url>`
(override `OLLAMA_URL`). Configure the defaults in `.env`:

```
OLLAMA_URL=http://localhost:11434
OLLAMA_MODEL=hf.co/LiquidAI/LFM2.5-2.6B-GGUF:latest
```

> Install the default model with: `ollama pull hf.co/LiquidAI/LFM2.5-2.6B-GGUF`

## Piping with jq

```bash
# Just the detection IDs
crow detections --severity-min 4 --json | jq -r '.detections[].detection_id'

# Count of hosts on Windows
crow hosts --filter "platform_name:'Windows'" --json | jq '.count'
```

> `--json` and `--base-url` are accepted both before and after the subcommand:
> `crow --json detections` and `crow detections --json` are equivalent.

## Exit codes

- `0` — success.
- `1` — API/auth error (message printed to stderr).
- `2` — bad invocation (unknown subcommand/flags).
