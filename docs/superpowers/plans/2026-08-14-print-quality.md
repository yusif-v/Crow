# Pretty Print for All Commands Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Give every Crow CLI command a dedicated, readable rich-formatted output — tables for lists, labeled cards for single records — while keeping `--json` and error handling byte-for-byte unchanged.

**Architecture:** New pure `render.py` module mapping command name → function that returns a rich renderable (`Table`, `Group`, `Text`). `cli.py` becomes a thin dispatcher that prints the renderable through a `Console`. `core.py` data shapes are untouched.

**Tech Stack:** Python 3 (stdlib + `rich`), `unittest` (repo has no pytest).

**Spec:** `docs/superpowers/specs/2026-08-14-print-quality-design.md`

## Global Constraints

- Python stdlib + `rich` only. No new deps beyond rich.
- `--json` output must remain byte-for-byte identical to current behavior.
- Errors print to stderr with exit code 1 (unchanged).
- All tests use `unittest`; run with `./.venv/bin/python -m unittest discover tests -v` or by module path, e.g. `./.venv/bin/python -m unittest tests.test_render -v`.
- Version bump: `core.VERSION = "0.2.2"`.
- Do NOT modify `core.py` return shapes or `server.py`.

---
### Task 1: Add `rich`, bump version, update smoke test

**Files:**
- Modify: `requirements.txt`
- Modify: `core.py:18`
- Modify: `tests/test_smoke.py:6-7`

**Interfaces:**
- Consumes: nothing (foundation task).
- Produces: `rich` importable in the venv; `core.VERSION == "0.2.2"`.

- [ ] **Step 1: Add rich to requirements.txt**

Append to `requirements.txt`:
```
rich>=15.0.0
```

- [ ] **Step 2: Install rich into the venv**

Run: `./.venv/bin/python -m pip install "rich>=15.0.0"`
Expected: `Successfully installed ... rich-15.0.0`

- [ ] **Step 3: Bump version in core.py**

Change line 18 from `VERSION = "0.2.1"` to `VERSION = "0.2.2"`.

- [ ] **Step 4: Update the smoke test**

In `tests/test_smoke.py`, change `test_version_is_021` to:

```python
    def test_version_is_022(self):
        self.assertEqual(core.VERSION, "0.2.2")
```

- [ ] **Step 5: Run tests**

Run: `./.venv/bin/python -m unittest discover tests -v`
Expected: all pass (25 tests).

- [ ] **Step 6: Commit**

```bash
git add requirements.txt core.py tests/test_smoke.py
git commit -m "feat: add rich dependency and bump to v0.2.2"
```

---
### Task 2: Create `render.py` with shared helpers

**Files:**
- Create: `render.py`
- Test: `tests/test_render.py`

**Interfaces:**
- Consumes: `core.py` result dicts (documented in spec).
- Produces (used by later tasks):
  - `_SEV_STYLES: dict[str, str]`, `_STATUS_STYLES: dict[str, str]`
  - `_sev_style(value) -> Text`
  - `_status_style(value) -> Text`
  - `_trunc(value, n=16) -> str`
  - `_collapse(values, max=3) -> str`
  - `_fmt_list(values) -> str | None`
  - `_fmt_timestamp(ts) -> str | None`
  - `_field(label, value) -> tuple[str, object]`
  - `_list_renderable(title, columns, rows, render_row) -> Table`
  - `_details(blocks, title=None) -> Group`

- [ ] **Step 1: Write the failing tests**

Create `tests/test_render.py`:

```python
import io
import unittest

from rich.console import Console

import render


def render_text(renderable, width=120):
    out = io.StringIO()
    console = Console(file=out, width=width, color_system=None)
    console.print(renderable)
    return out.getvalue()


class HelperTest(unittest.TestCase):
    def test_collapse_shows_overflow(self):
        self.assertEqual(render._collapse(["a", "b", "c", "d"]), "a, b, c (+1)")

    def test_collapse_short_list(self):
        self.assertEqual(render._collapse(["a", "b"]), "a, b")

    def test_collapse_empty(self):
        self.assertEqual(render._collapse([]), "-")

    def test_trunc_shortens(self):
        self.assertEqual(render._trunc("abcdefghijklmnopqrstuvwxyz", 10), "abcdefghij…")

    def test_trunc_short_value_unchanged(self):
        self.assertEqual(render._trunc("abc"), "abc")

    def test_fmt_list(self):
        self.assertEqual(render._fmt_list(["a", "b"]), "a, b")
        self.assertIsNone(render._fmt_list([]))

    def test_sev_style_critical_is_red(self):
        t = render._sev_style("Critical")
        self.assertIn("red", str(t.style))

    def test_sev_style_unknown_default(self):
        t = render._sev_style(None)
        self.assertIn("dim", str(t.style))

    def test_status_style_new_is_red(self):
        t = render._status_style("new")
        self.assertIn("red", str(t.style))

    def test_status_style_closed_is_green(self):
        t = render._status_style("closed")
        self.assertIn("green", str(t.style))


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `./.venv/bin/python -m unittest tests.test_render.HelperTest -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'render'`.

- [ ] **Step 3: Create `render.py` with the helpers**

```python
#!/usr/bin/env python3
"""
Crow — pure CLI rendering helpers.

Maps the plain result dicts from core.py to rich renderables. Every function
here is pure (dict in, renderable out); cli.py owns all I/O. Lists render as
boxed tables, single records as labeled details cards.
"""

from rich import box
from rich.console import Group
from rich.table import Table
from rich.text import Text

_SEV_STYLES = {
    "Critical": "bold red",
    "High": "bold magenta",
    "Medium": "yellow",
    "Low": "blue",
    "Informational": "dim",
}

_STATUS_STYLES = {
    "new": "red",
    "in_progress": "yellow",
    "closed": "green",
    "reopen": "green",
}


def _sev_style(value):
    if value is None:
        return Text("-", style="dim")
    return Text(str(value), style=_SEV_STYLES.get(str(value), "default"))


def _status_style(value):
    if value is None:
        return Text("-", style="dim")
    return Text(str(value), style=_STATUS_STYLES.get(str(value), "default"))


def _trunc(value, n=16):
    value = str(value)
    return value[:n] + "…" if len(value) > n else value


def _collapse(values, max=3):
    values = [str(v) for v in (values or []) if v]
    if not values:
        return "-"
    if len(values) > max:
        return f"{', '.join(values[:max])} (+{len(values) - max})"
    return ", ".join(values)


def _fmt_list(values):
    values = [str(v) for v in (values or []) if v]
    return ", ".join(values) if values else None


def _fmt_timestamp(ts):
    return str(ts) if ts else None


def _field(label, value):
    return label, value


def _to_text(value):
    if value is None:
        return None
    if isinstance(value, Text):
        return value
    value = str(value)
    return Text(value) if value and value != "None" else None


def _list_renderable(title, columns, rows, render_row):
    table = Table(title=title, box=box.ROUNDED, pad_edge=False, expand=False)
    for col in columns:
        table.add_column(col)
    if not rows:
        table.add_row(Text("(none)", style="dim"))
        return table
    for row in rows:
        table.add_row(*render_row(row))
    return table


def _details(blocks, title=None):
    parts = []
    if title:
        parts.append(Text(title, style="bold"))
        parts.append(Text("─" * 48, style="dim"))
    for heading, rows in blocks:
        if heading:
            parts.append(Text(""))
            parts.append(Text(heading, style="bold"))
        for label, value in rows:
            text = _to_text(value)
            if text is None:
                continue
            line = Text()
            line.append(f"{label:<16}", style="dim")
            line.append(text)
            parts.append(line)
    return Group(*parts)
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `./.venv/bin/python -m unittest tests.test_render.HelperTest -v`
Expected: PASS (12 tests).

- [ ] **Step 5: Commit**

```bash
git add render.py tests/test_render.py
git commit -m "feat: render helpers (styles, tables, details cards)"
```

---
### Task 3: List renderers (detections, alerts, hosts, incidents)

**Files:**
- Modify: `render.py`
- Test: `tests/test_render.py`

**Interfaces:**
- Consumes: `_list_renderable`, `_sev_style`, `_status_style`, `_trunc`, `_collapse` (Task 2).
- Produces (used by cli.py in Task 6):
  - `render_detections(result) -> Table`
  - `render_alerts(result) -> Table`
  - `render_hosts(result) -> Table`
  - `render_incidents(result) -> Table`

- [ ] **Step 1: Write the failing tests**

Append to `tests/test_render.py`:

```python
class ListRenderTest(unittest.TestCase):
    def test_detections_table(self):
        d = {"count": 1, "detections": [{
            "detection_id": "019ff670a1f...e9d8", "severity_name": "Critical",
            "status": "new", "tactic": "Exfiltration", "hostname": "web01",
        }]}
        text = render_text(render.render_detections(d))
        self.assertIn("Detections (1)", text)
        self.assertIn("Critical", text)
        self.assertIn("web01", text)

    def test_alerts_table(self):
        d = {"count": 1, "alerts": [{
            "id": "ngsiem:abc", "severity_name": "High", "status": "new",
            "hostname": "db01", "source_ips": ["10.20.4.2"],
            "created_timestamp": "2026-08-14T04:12:55Z",
        }]}
        text = render_text(render.render_alerts(d))
        self.assertIn("Alerts (1)", text)
        self.assertIn("10.20.4.2", text)
        self.assertIn("db01", text)

    def test_hosts_table(self):
        d = {"count": 1, "hosts": [{
            "hostname": "web01", "device_id": "1234", "platform_name": "Windows",
            "os_version": "Server 2022", "local_ip": "10.20.3.17", "status": "normal",
        }]}
        text = render_text(render.render_hosts(d))
        self.assertIn("Hosts (1)", text)
        self.assertIn("Windows", text)
        self.assertIn("10.20.3.17", text)

    def test_incidents_table(self):
        d = {"count": 1, "incidents": [{
            "incident_id": "ctg:1", "name": "Suspicious outbound",
            "severity_name": "High", "status": "new", "alert_count": 3,
            "hostnames": ["web01"],
        }]}
        text = render_text(render.render_incidents(d))
        self.assertIn("Incidents (1)", text)
        self.assertIn("Suspicious outbound", text)
        self.assertIn("web01", text)

    def test_empty_list_shows_none(self):
        text = render_text(render.render_detections({"detections": []}))
        self.assertIn("Detections", text)
        self.assertIn("(none)", text)
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `./.venv/bin/python -m unittest tests.test_render.ListRenderTest -v`
Expected: FAIL — `AttributeError: module 'render' has no attribute 'render_detections'`.

- [ ] **Step 3: Add the four list renderers**

Append to `render.py`:

```python
def _detection_row(r):
    return (
        Text(_trunc(r.get("detection_id") or r.get("id") or "-", 16)),
        _sev_style(r.get("severity_name")),
        _status_style(r.get("status")),
        Text(str(r.get("tactic") or "-")),
        Text(str(r.get("hostname") or "-")),
    )


def render_detections(d):
    rows = d.get("detections") or []
    return _list_renderable(
        f"Detections ({d.get('count', len(rows))})",
        ["ID", "Severity", "Status", "Tactic", "Host"],
        rows, _detection_row,
    )


def _alert_row(r):
    return (
        Text(_trunc(r.get("id") or "-", 16)),
        _sev_style(r.get("severity_name")),
        _status_style(r.get("status")),
        Text(str(r.get("hostname") or "-")),
        Text(_collapse(r.get("source_ips"))),
        Text(str(r.get("created_timestamp") or "-")),
    )


def render_alerts(d):
    rows = d.get("alerts") or []
    return _list_renderable(
        f"Alerts ({d.get('count', len(rows))})",
        ["ID", "Severity", "Status", "Host", "Source IPs", "Created"],
        rows, _alert_row,
    )


def _host_row(r):
    return (
        Text(str(r.get("hostname") or "-")),
        Text(_trunc(r.get("device_id") or "-", 12)),
        Text(str(r.get("platform_name") or "-")),
        Text(str(r.get("os_version") or "-")),
        Text(str(r.get("local_ip") or "-")),
        _status_style(r.get("status")),
    )


def render_hosts(d):
    rows = d.get("hosts") or []
    return _list_renderable(
        f"Hosts ({d.get('count', len(rows))})",
        ["Hostname", "ID", "Platform", "OS Version", "Local IP", "Status"],
        rows, _host_row,
    )


def _incident_row(r):
    return (
        Text(_trunc(r.get("incident_id") or "-", 16)),
        Text(str(r.get("name") or "-")),
        _sev_style(r.get("severity_name")),
        _status_style(r.get("status")),
        Text(str(r.get("alert_count") or "-")),
        Text(_collapse(r.get("hostnames"))),
    )


def render_incidents(d):
    rows = d.get("incidents") or []
    return _list_renderable(
        f"Incidents ({d.get('count', len(rows))})",
        ["ID", "Name", "Severity", "Status", "#Alerts", "Hosts"],
        rows, _incident_row,
    )
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `./.venv/bin/python -m unittest tests.test_render -v`
Expected: PASS (all tests, including Task 2's).

- [ ] **Step 5: Commit**

```bash
git add render.py tests/test_render.py
git commit -m "feat: rich table renderers for list commands"
```

---
### Task 4: Single-record card renderers (detection, alert, host, incident, ioc)

**Files:**
- Modify: `render.py`
- Test: `tests/test_render.py`

**Interfaces:**
- Consumes: `_details`, `_sev_style`, `_status_style`, `_fmt_list`, `_fmt_timestamp`, `_field` (Task 2).
- Produces (used by cli.py in Task 6):
  - `render_detection(result) -> Group | Text`
  - `render_alert(result) -> Group | Text`
  - `render_host(result) -> Group | Text`
  - `render_incident(result) -> Group | Text`
  - `render_ioc(result) -> Group | Text`

- [ ] **Step 1: Write the failing tests**

Append to `tests/test_render.py`:

```python
class CardRenderTest(unittest.TestCase):
    def test_detection_card(self):
        d = {"detection": {
            "detection_id": "019ff670a1f", "severity_name": "Critical",
            "status": "new", "tactic": "Exfiltration", "technique": "FTP - Outbound",
            "behavior": "Suspicious download", "description": "Archive staged",
            "hostname": "web01", "device_id": "1234", "local_ip": "10.20.3.17",
            "os_version": "Windows Server 2022", "user_names": ["jdoe"],
            "source_ips": ["10.20.3.17"], "filename": "data.tar.gz",
            "sha256": "a3f1", "created_timestamp": "2026-08-14T04:12:55Z",
        }}
        text = render_text(render.render_detection(d))
        self.assertIn("Detection 019ff670a1f", text)
        self.assertIn("Technique", text)
        self.assertIn("data.tar.gz", text)
        self.assertIn("jdoe", text)

    def test_detection_none(self):
        text = render_text(render.render_detection({"detection": None}))
        self.assertIn("(none)", text)

    def test_alert_card(self):
        d = {"alert": {
            "id": "ngsiem:abc", "name": "Suspicious", "severity_name": "High",
            "status": "new", "hostname": "db01", "source_ips": ["10.20.4.2"],
            "created_timestamp": "2026-08-14T04:12:55Z",
        }}
        text = render_text(render.render_alert(d))
        self.assertIn("ngsiem:abc", text)
        self.assertIn("Suspicious", text)

    def test_host_card(self):
        d = {"host": {
            "device_id": "1234", "hostname": "web01", "platform_name": "Windows",
            "os_version": "Server 2022", "status": "normal", "agent_version": "7.0",
            "local_ip": "10.20.3.17", "groups": ["Servers"],
        }}
        text = render_text(render.render_host(d))
        self.assertIn("web01", text)
        self.assertIn("Servers", text)

    def test_incident_card(self):
        d = {"incident": {
            "incident_id": "ctg:1", "name": "Suspicious outbound",
            "severity_name": "High", "status": "new", "hostnames": ["web01"],
            "alert_count": 3, "detection_ids": ["det:1"],
            "updated_timestamp": "2026-08-14T04:20:01Z",
        }}
        text = render_text(render.render_incident(d))
        self.assertIn("Suspicious outbound", text)
        self.assertIn("det:1", text)

    def test_ioc_card(self):
        d = {"indicators": [{
            "indicator": "8.8.8.8", "type": "ip_address",
            "malicious_confidence": 85, "actor": "PUNCHBUGGY",
            "reports": ["irc_payload"], "published_date": "2024-03-11T00:00:00Z",
            "first_seen": "2024-01-02T08:00:00Z",
        }]}
        text = render_text(render.render_ioc(d))
        self.assertIn("8.8.8.8", text)
        self.assertIn("PUNCHBUGGY", text)

    def test_ioc_none(self):
        text = render_text(render.render_ioc({"indicators": []}))
        self.assertIn("(none)", text)
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `./.venv/bin/python -m unittest tests.test_render.CardRenderTest -v`
Expected: FAIL — `AttributeError: module 'render' has no attribute 'render_detection'`.

- [ ] **Step 3: Add the card renderers**

Append to `render.py`:

```python
def render_detection(d):
    det = d.get("detection")
    if det is None:
        return Text("(none)", style="dim")
    return _details([
        (None, [
            _field("Detection ID", det.get("detection_id")),
            _field("Severity", _sev_style(det.get("severity_name"))),
            _field("Status", _status_style(det.get("status"))),
            _field("Tactic", det.get("tactic")),
            _field("Technique", det.get("technique")),
            _field("Behavior", det.get("behavior")),
            _field("Description", det.get("description")),
        ]),
        ("Host", [
            _field("Hostname", det.get("hostname")),
            _field("Device ID", det.get("device_id")),
            _field("Local IP", det.get("local_ip")),
            _field("External IP", det.get("external_ip")),
            _field("OS Version", det.get("os_version")),
            _field("Users", _fmt_list(det.get("user_names"))),
            _field("Source IPs", _fmt_list(det.get("source_ips"))),
        ]),
        ("Artifacts", [
            _field("Filename", det.get("filename")),
            _field("Filepath", det.get("filepath")),
            _field("CMDLine", det.get("cmdline")),
            _field("SHA256", det.get("sha256")),
        ]),
        ("Timeline", [
            _field("Created", _fmt_timestamp(det.get("created_timestamp"))),
            _field("Updated", _fmt_timestamp(det.get("updated_timestamp"))),
        ]),
    ], title=f"Detection {det.get('detection_id') or det.get('id')}")


def render_alert(d):
    a = d.get("alert")
    if a is None:
        return Text("(none)", style="dim")
    return _details([
        (None, [
            _field("ID", a.get("id")),
            _field("Name", a.get("name")),
            _field("Severity", _sev_style(a.get("severity_name"))),
            _field("Status", _status_style(a.get("status"))),
            _field("Tactic", a.get("tactic")),
            _field("Technique", a.get("technique")),
            _field("Host", a.get("hostname")),
            _field("Source IPs", _fmt_list(a.get("source_ips"))),
            _field("Created", _fmt_timestamp(a.get("created_timestamp"))),
            _field("Updated", _fmt_timestamp(a.get("updated_timestamp"))),
        ]),
    ], title=f"Alert {a.get('id')}")


def render_host(d):
    h = d.get("host")
    if h is None:
        return Text("(none)", style="dim")
    card = _details([
        (None, [
            _field("Device ID", h.get("device_id")),
            _field("Hostname", h.get("hostname")),
            _field("Platform", h.get("platform_name")),
            _field("OS Version", h.get("os_version")),
            _field("Status", _status_style(h.get("status"))),
            _field("Agent Version", h.get("agent_version")),
            _field("Local IP", h.get("local_ip")),
            _field("External IP", h.get("external_ip")),
            _field("First Seen", _fmt_timestamp(h.get("first_seen"))),
            _field("Last Seen", _fmt_timestamp(h.get("last_seen"))),
            _field("Product Type", h.get("product_type_desc")),
            _field("Groups", _fmt_list(h.get("groups"))),
        ]),
    ], title=f"Host {h.get('hostname') or h.get('device_id')}")
    parts = [card]
    others = [o for o in (d.get("hosts") or []) if o.get("device_id") != h.get("device_id")]
    if others:
        parts.append(Text(""))
        parts.append(Text("Other matching devices:", style="bold"))
        for o in others:
            parts.append(Text(f"  - {o.get('hostname') or '-'}  {o.get('device_id') or '-'}"))
        if d.get("note"):
            parts.append(Text(str(d["note"]), style="dim"))
    return Group(*parts)


def render_incident(d):
    inc = d.get("incident")
    if inc is None:
        return Text("(none)", style="dim")
    return _details([
        (None, [
            _field("Incident ID", inc.get("incident_id")),
            _field("Name", inc.get("name")),
            _field("Severity", _sev_style(inc.get("severity_name"))),
            _field("Status", _status_style(inc.get("status"))),
            _field("Hostnames", _fmt_list(inc.get("hostnames"))),
            _field("Alert Count", inc.get("alert_count")),
            _field("Detection IDs", _fmt_list(inc.get("detection_ids"))),
            _field("Created", _fmt_timestamp(inc.get("created_timestamp"))),
            _field("Updated", _fmt_timestamp(inc.get("updated_timestamp"))),
        ]),
    ], title=f"Incident {inc.get('incident_id')}")


def render_ioc(d):
    indicators = d.get("indicators") or []
    if not indicators:
        return Text("(none)", style="dim")
    cards = []
    for i in indicators:
        cards.append(_details([
            (None, [
                _field("Indicator", i.get("indicator")),
                _field("Type", i.get("type")),
                _field("Confidence", i.get("malicious_confidence")),
                _field("Actor", i.get("actor")),
                _field("Reports", _fmt_list(i.get("reports"))),
                _field("Malwares", _fmt_list(i.get("malwares"))),
                _field("Published", _fmt_timestamp(i.get("published_date"))),
                _field("First Seen", _fmt_timestamp(i.get("first_seen"))),
                _field("Last Seen", _fmt_timestamp(i.get("last_seen"))),
            ]),
        ], title=f"IOC {i.get('indicator')}")
        cards.append(Text(""))
    return Group(*cards)
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `./.venv/bin/python -m unittest tests.test_render -v`
Expected: PASS (all tests).

- [ ] **Step 5: Commit**

```bash
git add render.py tests/test_render.py
git commit -m "feat: labeled details-card renderers for single-record commands"
```

---
### Task 5: `ask` renderer and dispatcher

**Files:**
- Modify: `render.py`
- Test: `tests/test_render.py`

**Interfaces:**
- Consumes: nothing new from earlier tasks.
- Produces (used by cli.py in Task 6):
  - `render_ask(result) -> Group`
  - `render(cmd, result) -> RenderableType | None`

- [ ] **Step 1: Write the failing tests**

Append to `tests/test_render.py`:

```python
class AskAndDispatchTest(unittest.TestCase):
    def test_ask_narrative(self):
        d = {"function": "list_hosts", "args": {"limit": 1}, "narrative": "One host."}
        text = render_text(render.render_ask(d))
        self.assertIn("list_hosts", text)
        self.assertIn("One host.", text)

    def test_ask_result_dump(self):
        d = {"function": None, "args": {}, "narrative": None,
             "result": {"hosts": [{"hostname": "h"}]}}
        text = render_text(render.render_ask(d))
        self.assertIn("hostname", text)

    def test_render_unknown_is_none(self):
        self.assertIsNone(render.render("nope", {}))
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `./.venv/bin/python -m unittest tests.test_render.AskAndDispatchTest -v`
Expected: FAIL — `AttributeError: module 'render' has no attribute 'render_ask'`.

- [ ] **Step 3: Add `render_ask` and the dispatcher**

Append to `render.py`:

```python
def render_ask(d):
    import json

    parts = []
    if d.get("function"):
        args = ", ".join(f"{k}={v!r}" for k, v in (d.get("args") or {}).items())
        parts.append(Text(f"→ {d['function']}({args})", style="bold cyan"))
    if d.get("narrative"):
        parts.append(Text(str(d["narrative"])))
    elif d.get("result"):
        parts.append(Text(json.dumps(d.get("result"), indent=2, default=str)))
    return Group(*parts)


RENDERERS = {
    "detections": render_detections,
    "detection": render_detection,
    "alerts": render_alerts,
    "alert": render_alert,
    "hosts": render_hosts,
    "host": render_host,
    "incidents": render_incidents,
    "incident": render_incident,
    "ioc": render_ioc,
    "ask": render_ask,
}


def render(cmd, result):
    fn = RENDERERS.get(cmd)
    return fn(result) if fn else None
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `./.venv/bin/python -m unittest tests.test_render -v`
Expected: PASS (all tests).

- [ ] **Step 5: Commit**

```bash
git add render.py tests/test_render.py
git commit -m "feat: ask renderer and command dispatcher"
```

---
### Task 6: Rewire `cli.py` to the new renderers

**Files:**
- Modify: `cli.py`
- Test: `tests/test_cli_ask.py`

**Interfaces:**
- Consumes: `render.render(cmd, result)` and `render_ask` (Task 5).
- Produces: new `cli.py` behavior. `--json` and error paths unchanged.

- [ ] **Step 1: Write the failing test**

The existing `tests/test_cli_ask.py` must still pass. Add a test for a list command through the real dispatch path by appending to `tests/test_cli_ask.py`:

```python
    @mock.patch("core.list_detections")
    def test_detections_pretty(self, m_list):
        m_list.return_value = {"count": 1, "detections": [{
            "detection_id": "019ff670a1f", "severity_name": "Critical",
            "status": "new", "tactic": "Exfiltration", "hostname": "web01",
        }]}
        with mock.patch("sys.stdout") as m_out:
            cli.main(["detections", "--severity-min", "4"])
        calls = "".join(str(c) for c in m_out.write.call_args_list)
        self.assertIn("web01", calls)
        self.assertIn("Detections", calls)
```

- [ ] **Step 2: Run the new test to verify it fails**

Run: `./.venv/bin/python -m unittest tests.test_cli_ask.CLIAskTest.test_detections_pretty -v`
Expected: FAIL or no assertion hit — current `_print_detections` prints "Detections (1):" and a line containing "web01", so this test may pass already. Verify by running; if it passes, keep it as a regression guard and proceed.

- [ ] **Step 3: Rewire cli.py**

Replace the header and rendering section of `cli.py`. After the existing imports (`argparse`, `json`, `sys`, `core`), add:

```python
import render
from rich.console import Console
```

Delete the block from `# --- Human-friendly renderers ...` through the `RENDERERS = {...}` dict (lines ~24-93), replacing it with a retained safety-net generic printer:

```python
def _print_generic(label, d):
    for k, v in d.items():
        if isinstance(v, list) and v:
            print(f"{label} ({d.get('count', len(v))}):")
            for item in v[:25]:
                print(f"  - {json.dumps(item)[:200]}")
            return 0
    print(json.dumps(d, indent=2, default=str)[:4000])
    return 0
```

Replace the renderer dispatch at the end of `main()` (currently the `RENDERERS.get(...)` block):

```python
    if res.get("notice"):
        print(res["notice"], file=sys.stderr)

    rendered = render.render(args.cmd, res)
    if rendered is not None:
        Console().print(rendered)
        return 0
    return _print_generic(args.cmd, res)
```

Note: `Console()` is constructed at call time (not module import time) so tests that patch `sys.stdout` capture the rich output.

- [ ] **Step 4: Run all tests**

Run: `./.venv/bin/python -m unittest discover tests -v`
Expected: all tests pass, including `test_cli_ask.py` (narrative still printed) and the new `test_detections_pretty`.

- [ ] **Step 5: Manual smoke of `--json` path (no credentials needed)**

Run: `./.venv/bin/python cli.py detections --json 2>&1 | head -5`
Expected: prints raw JSON (may be an error dict if no creds — that is the unchanged contract).

- [ ] **Step 6: Commit**

```bash
git add cli.py tests/test_cli_ask.py
git commit -m "feat(cli): pretty-print all commands via render.py"
```

---
### Task 7: Docs update

**Files:**
- Modify: `docs/usage.md`
- Modify: `README.md`

**Interfaces:**
- Consumes: final CLI behavior (Task 6).
- Produces: updated user docs.

- [ ] **Step 1: Update docs/usage.md**

After the global flags table (line ~11), add a note:

```markdown
By default Crow prints human-friendly rich output (tables for lists, labeled
detail cards for single records, color-coded by severity/status). Pass `--json`
for the raw machine-readable payload instead.
```

Update the `--json` row in the flags table to:

```markdown
| `--json` | Print the raw JSON payload (pipe to `jq`). Human output is pretty-printed by default. |
```

- [ ] **Step 2: Update README.md**

Change the "What it can do" line from `(v0.2.0, read-only)` to `(v0.2.2, read-only)`.

Update the Status section (last paragraph) to mention v0.2.2:

```markdown
v0.2.2 — every command now prints rich, readable output (tables for lists,
labeled detail cards for single records, severity/status colors) while `--json`
remains the raw machine path.
```

- [ ] **Step 3: Commit**

```bash
git add docs/usage.md README.md
git commit -m "docs: document rich pretty-printing for v0.2.2"
```
