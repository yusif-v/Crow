#!/usr/bin/env python3
"""
Crow — shared read-only Falcon logic.

Imported by both the MCP server (server.py) and the CLI (cli.py) so the two
front-ends never diverge. Every function here is READ-ONLY. Credentials come
from a local, chmod-600 .env file (loaded via python-dotenv).
"""

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent / ".env")

# --- Identity -----------------------------------------------------------
VERSION = "0.2.3"

# --- Severity mapping (legacy 1-5 scale <-> unified alert severity_name) -
_SEV_LEVEL_TO_NAME = {
    1: ["Informational", "Low", "Medium", "High", "Critical"],
    2: ["Low", "Medium", "High", "Critical"],
    3: ["Medium", "High", "Critical"],
    4: ["High", "Critical"],
    5: ["Critical"],
}
_SEV_NAME_TO_LEVEL = {name: lvl for lvl, names in _SEV_LEVEL_TO_NAME.items() for name in names}

# Alert types that represent detections in the unified Alerts API (the
# legacy /detects API has been decommissioned by CrowdStrike).
DETECTION_ALERT_TYPES = ["correlation-detection"]
INCIDENT_SOURCE_TYPES = ["correlation-detection", "signal", "ldt", "ods", "automated-lead"]

# --- Base URL ----------------------------------------------------------
def make_client(cls, **kwargs):
    """Instantiate a FalconPy service class with explicit local credentials."""
    client_id = os.environ.get("FALCON_CLIENT_ID")
    client_secret = os.environ.get("FALCON_CLIENT_SECRET")
    if not client_id or not client_secret or client_id == "replace_me":
        raise RuntimeError(
            "FALCON_CLIENT_ID / FALCON_CLIENT_SECRET are not set. "
            "Edit the Crow project .env file."
        )
    base_url = os.environ.get("BASE_URL")
    if not base_url:
        raise RuntimeError(
            "BASE_URL is not set. Edit the Crow project .env file "
            "(e.g. https://api.us-2.crowdstrike.com)."
        )
    return cls(
        client_id=client_id,
        client_secret=client_secret,
        base_url=base_url.rstrip("/"),
        **kwargs,
    )


# --- Result helpers -----------------------------------------------------
def _ok(resp) -> bool:
    return isinstance(resp, dict) and resp.get("status_code") in (200, 207)


def _resources(resp) -> list:
    return (resp.get("body") or {}).get("resources", []) or []


def _err(resp) -> str:
    errs = (resp.get("body") or {}).get("errors", []) or []
    if errs:
        return "; ".join(str(e.get("message", e)) for e in errs)
    return f"HTTP {resp.get('status_code')}"


def _clip(obj, limit: int = 25):
    if isinstance(obj, list) and len(obj) > limit:
        return obj[:limit]
    return obj


# --- Lazy client singletons --------------------------------------------
_CLIENTS = {}


def _client(name: str):
    if name not in _CLIENTS:
        from falconpy import Alerts, Hosts, Intel, SpotlightVulnerabilities

        mapping = {
            "alerts": Alerts,
            "hosts": Hosts,
            "intel": Intel,
            "vulnerabilities": SpotlightVulnerabilities,
        }
        _CLIENTS[name] = make_client(mapping[name])
    return _CLIENTS[name]


# --- Read-only operations (return plain dicts) -------------------------
def _severity_fql(severity_min: int) -> str:
    """Map the legacy 1-5 severity level to a unified severity_name filter."""
    names = _SEV_LEVEL_TO_NAME.get(int(severity_min), _SEV_LEVEL_TO_NAME[3])
    quoted = ", ".join(f"'{n}'" for n in names)
    return f"severity_name:[{quoted}]"


def _hostname_of(a: dict) -> str:
    """Best-effort hostname from a Falcon alert/device payload."""
    dev = a.get("device") or {}
    return dev.get("hostname") or (a.get("host_names") or [None])[0] or ""


def _detection_from_alert(a: dict) -> dict:
    """Normalize a detection-type alert into the legacy detection shape.

    Includes the rich fields analysts actually need (users, source IPs, file
    artifacts, event ids) rather than only the legacy summary keys.
    """
    dev = a.get("device") or {}
    return {
        "detection_id": a.get("detection_id") or a.get("id"),
        "id": a.get("id"),
        "composite_id": a.get("composite_id"),
        "severity_name": a.get("severity_name"),
        "max_severity": _SEV_NAME_TO_LEVEL.get(a.get("severity_name")),
        "status": a.get("status"),
        "tactic": a.get("tactic"),
        "technique": a.get("technique"),
        "behavior": a.get("name"),
        "display_name": a.get("display_name"),
        "description": a.get("description"),
        "hostname": _hostname_of(a),
        "device_id": dev.get("device_id"),
        "local_ip": dev.get("local_ip"),
        "external_ip": dev.get("external_ip"),
        "os_version": dev.get("os_version"),
        "users": a.get("users") or [],
        "user_names": list({u.get("user_name") for u in (a.get("users") or []) if u.get("user_name")}),
        "source_ips": a.get("source_ips") or [],
        "destination_ips": a.get("destination_ips") or [],
        "source_hosts": a.get("source_hosts") or [],
        "filename": a.get("filename"),
        "filepath": a.get("filepath"),
        "cmdline": a.get("cmdline"),
        "sha256": a.get("sha256"),
        "event_ids": a.get("event_ids"),
        "created_timestamp": a.get("created_timestamp"),
        "updated_timestamp": a.get("updated_timestamp"),
        "_alert_type": a.get("type"),
    }


def _query_ids(client, method, params: dict, limit: int, page: int = 500):
    """Page through a Falcon query and collect up to `limit` resource ids."""
    ids = []
    offset = 0
    while len(ids) < limit:
        p = dict(params)
        p["limit"] = min(page, limit - len(ids))
        p["offset"] = offset
        resp = method(parameters=p)
        if not _ok(resp):
            return None, _err(resp)
        batch = _resources(resp)
        if not batch:
            break
        ids.extend(batch)
        offset += len(batch)
        if len(batch) < p["limit"]:
            break
    return ids[:limit], None


def list_detections(filter: str = "", severity_min: int = 3, limit: int = 25,
                    sort: str = "created_timestamp|desc") -> dict:
    if filter:
        fql = f"type:'{DETECTION_ALERT_TYPES[0]}'+{filter}"
    else:
        fql = f"type:'{DETECTION_ALERT_TYPES[0]}'+{_severity_fql(severity_min)}"
    ids, err = _query_ids(
        _client("alerts"), _client("alerts").query_alerts_v2,
        {"filter": fql, "sort": sort}, limit,
    )
    if err:
        return {"error": err}
    if not ids:
        return {"detections": []}
    det = _client("alerts").get_alerts_v2(composite_ids=ids)
    if not _ok(det):
        return {"error": f"details: {_err(det)}"}
    rows = [_detection_from_alert(a) for a in _resources(det)]
    return {"count": len(rows), "detections": rows}


def get_detection(detection_id: str) -> dict:
    resp = _client("alerts").query_alerts_v2(
        parameters={"filter": f"detection_id:'{detection_id}'", "limit": 10}
    )
    if not _ok(resp):
        return {"error": _err(resp)}
    ids = _resources(resp)
    if not ids:
        return {"detection": None, "note": f"No detection found with id '{detection_id}'"}
    det = _client("alerts").get_alerts_v2(composite_ids=ids)
    if not _ok(det):
        return {"error": f"details: {_err(det)}"}
    rows = [_detection_from_alert(a) for a in _resources(det)]
    return {"detection": rows[0] if rows else None}


def _alert_summary(a: dict) -> dict:
    """Attach host/ip fields to an alert for friendly rendering."""
    return {
        "id": a.get("id"),
        "composite_id": a.get("composite_id"),
        "name": a.get("name"),
        "severity": a.get("severity"),
        "severity_name": a.get("severity_name"),
        "status": a.get("status"),
        "tactic": a.get("tactic"),
        "technique": a.get("technique"),
        "hostname": _hostname_of(a),
        "source_ips": a.get("source_ips") or [],
        "created_timestamp": a.get("created_timestamp"),
        "updated_timestamp": a.get("updated_timestamp"),
    }


def list_alerts(filter: str = "", limit: int = 25,
                sort: str = "created_timestamp|desc") -> dict:
    ids, err = _query_ids(
        _client("alerts"), _client("alerts").query_alerts_v2,
        {"filter": filter, "sort": sort}, limit,
    )
    if err:
        return {"error": err}
    if not ids:
        return {"alerts": []}
    det = _client("alerts").get_alerts_v2(composite_ids=ids)
    if not _ok(det):
        return {"error": f"details: {_err(det)}"}
    rows = [_alert_summary(a) for a in _resources(det)]
    return {"count": len(rows), "alerts": rows}


def get_alert(alert_id: str) -> dict:
    det = _client("alerts").get_alerts_v2(composite_ids=[alert_id])
    if _ok(det) and _resources(det):
        return {"alert": _alert_summary(_resources(det)[0])}
    # Fall back: the caller may have passed the alert's `id` field rather than
    # its composite_id (e.g. copied from `crow alerts` output).
    q = _client("alerts").query_alerts_v2(
        parameters={"filter": f"id:'{alert_id}'", "limit": 10}
    )
    if not _ok(q):
        return {"error": _err(q)}
    ids = _resources(q)
    if not ids:
        return {"alert": None}
    det = _client("alerts").get_alerts_v2(composite_ids=ids)
    if not _ok(det):
        return {"error": f"details: {_err(det)}"}
    res = _resources(det)
    return {"alert": _alert_summary(res[0]) if res else None}


def _host_summary(h: dict) -> dict:
    return {
        "device_id": h.get("device_id"),
        "hostname": h.get("hostname"),
        "platform_name": h.get("platform_name"),
        "os_version": h.get("os_version"),
        "status": h.get("status"),
        "agent_version": h.get("agent_version"),
        "local_ip": h.get("local_ip"),
        "external_ip": h.get("external_ip"),
        "last_seen": h.get("last_seen"),
        "first_seen": h.get("first_seen"),
        "product_type_desc": h.get("product_type_desc"),
        "groups": h.get("groups"),
    }


def list_hosts(filter: str = "", limit: int = 25) -> dict:
    ids, err = _query_ids(
        _client("hosts"), _client("hosts").query_devices_by_filter,
        {"filter": filter}, limit,
    )
    if err:
        return {"error": err}
    if not ids:
        return {"hosts": []}
    det = _client("hosts").get_device_details(ids=ids)
    if not _ok(det):
        return {"error": f"details: {_err(det)}"}
    rows = [_host_summary(h) for h in _resources(det)]
    return {"count": len(rows), "hosts": rows}


def get_host(hostname: str = "", device_id: str = "") -> dict:
    if device_id:
        det = _client("hosts").get_device_details(ids=[device_id])
        if not _ok(det):
            return {"error": _err(det)}
        res = _resources(det)
        return {"host": _host_summary(res[0]) if res else None}
    if hostname:
        q = _client("hosts").query_devices_by_filter(
            parameters={"filter": f"hostname:'{hostname}'", "limit": 500}
        )
        if not _ok(q):
            return {"error": _err(q)}
        ids = _resources(q)
        if not ids:
            return {"error": f"Host not found: {hostname}"}
        det = _client("hosts").get_device_details(ids=ids)
        if not _ok(det):
            return {"error": _err(det)}
        res = _resources(det)
        if len(res) == 1:
            return {"host": _host_summary(res[0])}
        # Multiple devices share this hostname (e.g. re-imaged / duplicate agent
        # IDs). Return all of them so the caller can pick by device_id.
        return {
            "host": _host_summary(res[0]),
            "hosts": [_host_summary(h) for h in res],
            "note": f"{len(res)} devices match hostname '{hostname}' — refine by --id to disambiguate",
        }
    return {"error": "Provide hostname or device_id"}


def _incident_group_key(a: dict) -> str:
    """Group key for synthesizing incidents from related detection alerts.

    The legacy Incidents API was removed by CrowdStrike (Mar 2026), so incidents
    are re-synthesized by grouping detection-type alerts that share a control
    graph. Falls back to the composite id when no control graph is present.
    """
    return a.get("control_graph_id") or a.get("aggregate_id") or a.get("composite_id") or a.get("id")


def _synthesize_incidents(alerts: list) -> list:
    groups = {}
    for a in alerts:
        groups.setdefault(_incident_group_key(a), []).append(a)

    incidents = []
    for key, members in groups.items():
        top = max(members, key=lambda m: (m.get("severity") or 0, m.get("created_timestamp") or ""))
        hostnames = sorted({
            (m.get("device") or {}).get("hostname") or (m.get("host_names") or [None])[0]
            for m in members if (m.get("device") or {}).get("hostname") or (m.get("host_names") or [None])[0]
        })
        incidents.append({
            "incident_id": key,
            "name": top.get("name"),
            "severity": top.get("severity"),
            "severity_name": top.get("severity_name"),
            "status": top.get("status"),
            "hostnames": hostnames,
            "created_timestamp": min((m.get("created_timestamp") or "") for m in members),
            "updated_timestamp": max((m.get("updated_timestamp") or "") for m in members),
            "alert_count": len(members),
            "detection_ids": [m.get("detection_id") for m in members if m.get("detection_id")],
            "alert_types": sorted({m.get("type") for m in members}),
        })
    incidents.sort(key=lambda i: i.get("updated_timestamp") or i.get("created_timestamp") or "", reverse=True)
    return incidents


def list_incidents(filter: str = "", limit: int = 25,
                   sort: str = "updated_timestamp|desc") -> dict:
    if filter:
        fql = f"type:{INCIDENT_SOURCE_TYPES}+{filter}"
    else:
        fql = f"type:{INCIDENT_SOURCE_TYPES}"
    # Incidents are synthesized from alerts that share a control graph, so
    # fetch more raw alerts than the requested incident count to allow grouping.
    raw_limit = min(max(limit * 5, 100), 2000)
    ids, err = _query_ids(
        _client("alerts"), _client("alerts").query_alerts_v2,
        {"filter": fql, "sort": sort}, raw_limit,
    )
    if err:
        return {"error": err}
    if not ids:
        return {"incidents": []}
    det = _client("alerts").get_alerts_v2(composite_ids=ids)
    if not _ok(det):
        return {"error": f"details: {_err(det)}"}
    incidents = _synthesize_incidents(_resources(det))
    return {"count": len(incidents), "incidents": _clip(incidents, limit)}


def get_incident(incident_id: str) -> dict:
    if incident_id.startswith("ctg:") or incident_id.startswith("aggind:"):
        fql = f"{'control_graph_id' if incident_id.startswith('ctg:') else 'aggregate_id'}:'{incident_id}'"
        resp = _client("alerts").query_alerts_v2(parameters={"filter": fql, "limit": 100})
        if not _ok(resp):
            return {"error": _err(resp)}
        ids = _resources(resp)
        if ids:
            det = _client("alerts").get_alerts_v2(composite_ids=ids)
            if not _ok(det):
                return {"error": f"details: {_err(det)}"}
            inc = _synthesize_incidents(_resources(det))
            return {"incident": inc[0] if inc else None}
        return {"incident": None, "note": f"No incident found with id '{incident_id}'"}
    det = _client("alerts").get_alerts_v2(composite_ids=[incident_id])
    if not _ok(det):
        return {"error": _err(det)}
    res = _resources(det)
    return {"incident": _synthesize_incidents(res)[0] if res else None}


def lookup_ioc(indicator: str, indicator_type: str = "ip_address") -> dict:
    resp = _client("intel").query_indicator_entities(
        parameters={"filter": f"indicator:'{indicator}'+type:'{indicator_type}'", "limit": 50}
    )
    if not _ok(resp):
        code = resp.get("status_code")
        err = _err(resp)
        if code == 403:
            return {
                "error": f"IOC lookup requires the falconx-indicators:read scope (HTTP 403: {err}). "
                         "Add that scope to your Crow API client and re-run.",
            }
        return {"error": err}
    ids = _resources(resp)
    if not ids:
        return {"indicators": [], "note": "No matching indicators found"}
    det = _client("intel").get_indicator_entities(ids=ids)
    if not _ok(det):
        return {"error": f"details: {_err(det)}"}
    return {"count": len(_resources(det)), "indicators": _clip(_resources(det), 25)}


def _vuln_summary(v: dict) -> dict:
    cve = v.get("cve") or {}
    host = v.get("host_info") or {}
    apps = v.get("apps") or []
    return {
        "id": v.get("id"),
        "cve_id": cve.get("id"),
        "severity": cve.get("severity"),
        "base_score": cve.get("base_score"),
        "exploit_status": cve.get("exploit_status"),
        "status": v.get("status"),
        "hostname": host.get("hostname"),
        "device_id": v.get("aid"),
        "platform_name": host.get("platform_name"),
        "product_name_version": [f"{a.get('product_name_version')}" for a in apps if a.get("product_name_version")],
        "created_timestamp": v.get("created_timestamp"),
        "updated_timestamp": v.get("updated_timestamp"),
    }


def list_vulnerabilities(filter: str = "", severity: str = "", limit: int = 25,
                         sort: str = "updated_timestamp|desc") -> dict:
    fql = f"cve.severity:'{severity}'" if severity else ""
    if filter:
        fql = f"{fql}+{filter}" if fql else filter
    ids, err = _query_ids(
        _client("vulnerabilities"), _client("vulnerabilities").query_vulnerabilities,
        {"filter": fql, "sort": sort} if fql else {"sort": sort}, limit,
    )
    if err:
        return {"error": err}
    if not ids:
        return {"vulnerabilities": []}
    det = _client("vulnerabilities").get_vulnerabilities(ids=ids)
    if not _ok(det):
        return {"error": f"details: {_err(det)}"}
    rows = [_vuln_summary(v) for v in _resources(det)]
    return {"count": len(rows), "vulnerabilities": rows}


def get_vulnerability(vulnerability_id: str) -> dict:
    det = _client("vulnerabilities").get_vulnerabilities(ids=[vulnerability_id])
    if not _ok(det):
        return {"error": _err(det)}
    res = _resources(det)
    if not res:
        return {"vulnerability": None, "note": f"No vulnerability found with id '{vulnerability_id}'"}
    return {"vulnerability": _vuln_summary(res[0])}


def _ollama_client(model: str | None = None, ollama_url: str | None = None):
    from llm import OllamaClient
    url = ollama_url or os.environ.get("OLLAMA_URL", "http://localhost:11434")
    mdl = model or os.environ.get("OLLAMA_MODEL", "hf.co/LiquidAI/LFM2.5-2.6B-GGUF:latest")
    return OllamaClient(url=url, model=mdl)


def ask(question: str, model: str | None = None, ollama_url: str | None = None) -> dict:
    """Answer a natural-language question by mapping it to a read-only function."""
    try:
        client = _ollama_client(model, ollama_url)
        if not client.is_available():
            raise Exception("not available")
    except Exception as e:
        return {
            "question": question,
            "function": None,
            "args": {},
            "result": {},
            "narrative": None,
            "ollama_ok": False,
            "notice": f"Ollama unavailable — add OLLAMA_URL/OLLAMA_MODEL to .env or start Ollama ({e}).",
        }

    from llm import pick_function, summarize
    picked = pick_function(client, question)
    if not picked:
        return {
            "question": question,
            "function": None,
            "args": {},
            "result": {},
            "narrative": None,
            "ollama_ok": False,
            "notice": "Could not map the question to a Crow function (Ollama response unparseable).",
        }

    from funcs import call_core
    result = {}
    try:
        result = call_core(picked["function"], picked["args"])
    except Exception as e:
        result = {"error": str(e)}

    narrative = summarize(client, question, result) if not result.get("error") else None
    return {
        "question": question,
        "function": picked["function"],
        "args": picked["args"],
        "result": result,
        "narrative": narrative,
        "ollama_ok": True,
    }
