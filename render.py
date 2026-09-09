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
    "CRITICAL": "bold red",
    "HIGH": "bold magenta",
    "MEDIUM": "yellow",
    "LOW": "blue",
}

_STATUS_STYLES = {
    "new": "red",
    "open": "red",
    "in_progress": "yellow",
    "closed": "green",
    "reopen": "green",
    "expired": "dim",
    "normal": "green",
    "contained": "yellow",
    "lost_contact": "red",
    "offline": "dim",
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
    table = Table(
        title=title, title_style="bold cyan", box=box.ROUNDED,
        pad_edge=False, expand=False, header_style="bold",
        row_styles=["", "dim"],
    )
    for col in columns:
        table.add_column(col, no_wrap=True, overflow="ellipsis")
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


def _vuln_row(r):
    return (
        Text(str(r.get("cve_id") or "-")),
        _sev_style(r.get("severity")),
        Text(str(r.get("base_score") or "-")),
        _status_style(r.get("status")),
        Text(str(r.get("hostname") or "-")),
        Text(str(r.get("exploit_status") or "-")),
    )


def render_vulnerabilities(d):
    rows = d.get("vulnerabilities") or []
    return _list_renderable(
        f"Vulnerabilities ({d.get('count', len(rows))})",
        ["CVE", "Severity", "Score", "Status", "Host", "Exploit Status"],
        rows, _vuln_row,
    )


def render_vulnerability(d):
    v = d.get("vulnerability")
    if v is None:
        note = Text(str(d.get("note")), style="dim") if d.get("note") else None
        return Group(Text("(none)", style="dim"), note) if note else Text("(none)", style="dim")
    return _details([
        (None, [
            _field("CVE", v.get("cve_id")),
            _field("Severity", _sev_style(v.get("severity"))),
            _field("Base Score", v.get("base_score")),
            _field("Exploit Status", v.get("exploit_status")),
            _field("Status", _status_style(v.get("status"))),
        ]),
        ("Host", [
            _field("Hostname", v.get("hostname")),
            _field("Device ID", v.get("device_id")),
            _field("Platform", v.get("platform_name")),
        ]),
        ("Affected Products", [
            _field("Products", _fmt_list(v.get("product_name_version"))),
        ]),
        ("Timeline", [
            _field("Created", _fmt_timestamp(v.get("created_timestamp"))),
            _field("Updated", _fmt_timestamp(v.get("updated_timestamp"))),
        ]),
    ], title=f"Vulnerability {v.get('cve_id') or v.get('id')}" if (v.get("cve_id") or v.get("id")) else "Vulnerability")


def render_detection(d):
    det = d.get("detection")
    if det is None:
        note = Text(str(d.get("note")), style="dim") if d.get("note") else None
        return Group(Text("(none)", style="dim"), note) if note else Text("(none)", style="dim")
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
    ], title=f"Detection {det.get('detection_id') or det.get('id')}" if (det.get("detection_id") or det.get("id")) else "Detection")


def render_alert(d):
    a = d.get("alert")
    if a is None:
        note = Text(str(d.get("note")), style="dim") if d.get("note") else None
        return Group(Text("(none)", style="dim"), note) if note else Text("(none)", style="dim")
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
    ], title=f"Alert {a.get('id')}" if a.get("id") else "Alert")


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
    ], title=f"Host {h.get('hostname') or h.get('device_id')}" if (h.get("hostname") or h.get("device_id")) else "Host")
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
        note = Text(str(d.get("note")), style="dim") if d.get("note") else None
        return Group(Text("(none)", style="dim"), note) if note else Text("(none)", style="dim")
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
    ], title=f"Incident {inc.get('incident_id')}" if inc.get("incident_id") else "Incident")


def render_ioc(d):
    indicators = d.get("indicators") or []
    if not indicators:
        note = Text(str(d.get("note")), style="dim") if d.get("note") else None
        return Group(Text("(none)", style="dim"), note) if note else Text("(none)", style="dim")
    cards = []
    for i in indicators:
        cards.append(_details([
            (None, [
                _field("Indicator", i.get("indicator")),
                _field("Type", i.get("type")),
                _field("Confidence", i.get("malicious_confidence")),
                _field("Actor", _fmt_list(i.get("actors") or i.get("actor"))),
                _field("Reports", _fmt_list(i.get("reports"))),
                _field("Malware Families", _fmt_list(i.get("malware_families") or i.get("malwares"))),
                _field("Published", _fmt_timestamp(i.get("published_date"))),
                _field("First Seen", _fmt_timestamp(i.get("first_seen"))),
                _field("Last Seen", _fmt_timestamp(i.get("last_seen"))),
            ]),
        ], title=f"IOC {i.get('indicator')}"))
        cards.append(Text(""))
    return Group(*cards)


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
    "vulnerabilities": render_vulnerabilities,
    "vulnerability": render_vulnerability,
    "ioc": render_ioc,
    "ask": render_ask,
}


def render(cmd, result):
    fn = RENDERERS.get(cmd)
    return fn(result) if fn else None
