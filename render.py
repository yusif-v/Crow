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
