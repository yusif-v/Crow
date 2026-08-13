# Pretty print for all commands (Crow v0.2.2)

Date: 2026-08-14
Status: Approved (in brainstorming)

## Problem

Crow's human-readable CLI output is inconsistent. Five commands — `detection`,
`alert`, `host`, `incident`, and `ioc` — fall back to `_print_generic`, which
dumps raw JSON to the terminal unless the user passes `--json`. The four list
commands (`detections`, `alerts`, `hosts`, `incidents`) use compact one-line
rows with no alignment, wrapping, or color. The goal for 0.2.x is quality,
scannable human output for every command.

## Goals

- Every command gets a dedicated, readable renderer.
- Lists render as proper tables (rich `Table`).
- Single-record commands render as labeled details cards.
- Semantic severity/status coloring.
- `--json` and error handling stay byte-for-byte unchanged.
- Rendering is pure and unit-testable without touching stdout.

## Non-goals

- No changes to `core.py` data shapes (renderers consume existing dicts).
- No change to the MCP server (`server.py`).
- No change to the `--json` / piping contract.
- No pagination or sort changes.

## Architecture

### New module `render.py`

A `RENDERERS` dict mapping command name → callable, plus a dispatcher:

```python
def render(cmd: str, result: dict) -> RenderableType | None:
    fn = RENDERERS.get(cmd)
    return fn(result) if fn else None
```

One renderer per command:

| Renderer | Consumes |
|---|---|
| `render_detections` | `{"count", "detections": [...]}` |
| `render_detection` | `{"detection"}` |
| `render_alerts` | `{"count", "alerts": [...]}` |
| `render_alert` | `{"alert"}` |
| `render_hosts` | `{"count", "hosts": [...]}` |
| `render_host` | `{"host"}` (plus optional `hosts` + `note` for disambiguation) |
| `render_incidents` | `{"count", "incidents": [...]}` |
| `render_incident` | `{"incident"}` |
| `render_ioc` | `{"indicators": [...]}` |
| `render_ask` | `{"function", "args", "narrative", "result", "ollama_ok", "notice"}` |

Renderers return rich renderables (`Table`, `Text`, `Group`). They are pure:
dict in, renderable out, no I/O.

Shared helpers in `render.py`:

- `_sev_style(severity_name) -> Text` — semantic severity coloring.
- `_status_style(status) -> Text` — semantic status coloring.
- `_list_renderable(title, columns, rows, render_row, count)` — builds a boxed
  rich `Table` for list commands.
- `_details(rows, title=None)` — builds the labeled two-column card layout.
- `_collapse(values, max=3)` — `db01, app02 (+3)` style truncation for long
  lists.
- `_field(name, value)` / section helpers for cards.
- `_fmt_timestamp`, `_fmt_list` — small value formatters.

### Color map

Severity:

| Severity | Style |
|---|---|
| Critical | red |
| High | magenta |
| Medium | yellow |
| Low | blue |
| Informational | dim |
| unknown | default |

Status:

| Status | Style |
|---|---|
| new | red |
| in_progress | yellow |
| closed | green |
| reopen | green |
| unknown | default |

### `cli.py` changes

- Add a module-level `console = Console()`.
- Remove `_print_detections`, `_print_alerts`, `_print_hosts`, `_print_incidents`,
  `_print_ask`, `_print_generic`, and the `RENDERERS` dict.
- In `main()`, after the `--json` and error branches:

```python
rendered = render.render(args.cmd, res)
if rendered is not None:
    console.print(rendered)
    return 0
```

- The `_print_generic` JSON dump remains as a safety net for any command without
  a renderer (currently none). Implemented as a small local function in `cli.py`
  or kept in `render.py` as `render_generic`.

### Value formatting

- Multi-value fields (users, source_ips, groups) render comma-joined.
- Long ID/hash fields (detection_id, composite_id, sha256, device_id) are
  truncated in tables to ~12-16 chars with `…`; cards show the full value.
- `hostnames`/`hosts` collapse via `_collapse` to avoid wide tables.
- Empty result sets render the table header with a dim `(none)` row.
- `None` single records render a dim `(none)` line.

## Per-command renderers

### Lists (rich `Table`)

| Command | Columns |
|---|---|
| detections | ID, Severity, Status, Tactic, Host |
| alerts | ID, Severity, Status, Host, Source IPs, Created |
| hosts | Hostname, ID, Platform, OS Version, Local IP, Status |
| incidents | ID, Name, Severity, Status, #Alerts, Hosts |

Tables get a title (`Detections (3)`) and a boxed style. Severity and status
columns use the color helpers. Host column reads the `hostname` field already
present on each record (populated by core's `_hostname_of`), so render.py has no
core dependency.

### Single-record cards (labeled two-column)

- **detection**: detection_id, severity, status, tactic, technique, behavior,
  description (wrapped), host, device_id, local_ip, external_ip, os_version,
  users, source_ips, filename, filepath, cmdline, sha256, created, updated.
  Empty fields omitted.
- **alert**: id, name, severity, status, tactic, technique, host, source_ips,
  created, updated.
- **host**: device_id, hostname, platform_name, os_version, status, agent_version,
  local_ip, external_ip, first_seen, last_seen, product_type_desc, groups.
- **incident**: incident_id, name, severity, status, hostnames, alert_count,
  detection_ids, created, updated.
- **ioc**: for each indicator in `indicators`: indicator, type, malicious,
  malicious_confidence, actor, reports, malwares, published, first_seen,
  last_seen. Multiple indicators print sequentially, separated by a blank line.

The `host` disambiguation case (`hosts` + `note`) renders the primary card
followed by a list of the other matching devices and the note.

### `ask`

- Ollama unavailable / unparseable: keep the existing `notice` line (stderr).
- Function mapping line: `→ function(arg=..., ...)`.
- Narrative rendered as wrapped `Text`.
- When no narrative: raw `result` dumped as before.

## Error handling

- `--json` and the existing stderr error path in `cli.py` are unchanged.
- `render()` returning `None` (unknown command) → fall back to the generic JSON
  dump.
- Missing/empty fields are skipped in cards, shown as `-` in tables.

## Testing

### New `tests/test_render.py`

Helpers: `render_text(renderable)` → capture rich output into a string via
`console = Console(file=io.StringIO(), width=120)`.

Cases:

- One test per command renderer with a small fixture dict asserting key labels
  and values appear in the captured text.
- `_sev_style` / `_status_style` return styled text with expected style names.
- Empty list → header present, `(none)` row present.
- Empty single record → dim `(none)`.
- `_collapse(["a","b","c","d"])` → `a, b, c (+1)`.
- Long ID truncation in a table.
- `render("unknown", {})` → `None`.

### Existing tests

- `tests/test_cli_ask.py` must keep passing (narrative still printed).
- `tests/test_smoke.py` version assertion updated to `0.2.2`.

## Dependencies / docs

- Add `rich` to `requirements.txt`.
- Bump `core.VERSION` to `0.2.2`.
- `docs/usage.md`: note that default output is pretty-printed; `--json` remains
  the raw machine path.
- `README.md`: version line and Status section mention v0.2.2 pretty printing.
