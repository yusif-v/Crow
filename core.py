#!/usr/bin/env python3
"""
Crow — shared read-only Falcon logic (codename: Huginn).

Imported by both the MCP server (server.py) and the CLI (cli.py) so the two
front-ends never diverge. Every function here is READ-ONLY. Credentials come
from a local, chmod-600 .env file (loaded via python-dotenv).
"""

import os
import time
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent / ".env")

# --- Identity -----------------------------------------------------------
CODENAME = "Huginn"
VERSION = "0.1.0"

# --- Cloud region resolution -------------------------------------------
CLOUD_BASE = {
    "us-1": "api.crowdstrike.com",
    "us-2": "api.us-2.crowdstrike.com",
    "eu-1": "api.eu-1.crowdstrike.com",
    "us-gov-1": "api.laggar.gcw.crowdstrike.com",
}


def region_value(env_cloud: str | None) -> str:
    """Map FALCON_CLOUD env to a FalconPy `cloud` arg.

    'auto'/empty -> FalconPy auto-discovers the region (universal app, no
    hardcoding). Any known region -> that region. Unknown -> helpful error.
    """
    c = (env_cloud or "auto").strip().lower()
    if c in ("", "auto", "autodetect"):
        return "auto"
    if c not in CLOUD_BASE:
        raise ValueError(
            f"Unknown FALCON_CLOUD '{c}'. Use one of: "
            f"{', '.join(CLOUD_BASE)} (or 'auto' for universal/auto-detect)."
        )
    return c


def make_client(cls, **kwargs):
    """Instantiate a FalconPy service class with explicit local credentials."""
    client_id = os.environ.get("FALCON_CLIENT_ID")
    client_secret = os.environ.get("FALCON_CLIENT_SECRET")
    if not client_id or not client_secret or client_id == "replace_me":
        raise RuntimeError(
            "FALCON_CLIENT_ID / FALCON_CLIENT_SECRET are not set. "
            "Edit the Crow project .env file."
        )
    cloud = region_value(os.environ.get("FALCON_CLOUD"))
    return cls(
        client_id=client_id,
        client_secret=client_secret,
        base_url=CLOUD_BASE.get(cloud, None) if cloud != "auto" else None,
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
        from falconpy import Alerts, Detects, Hosts, Incidents, Intel

        mapping = {
            "alerts": Alerts,
            "detects": Detects,
            "hosts": Hosts,
            "incidents": Incidents,
            "intel": Intel,
        }
        _CLIENTS[name] = make_client(mapping[name])
    return _CLIENTS[name]


# --- Read-only operations (return plain dicts) -------------------------
def list_detections(filter: str = "", severity_min: int = 3, limit: int = 25,
                    sort: str = "last_behavior|desc") -> dict:
    fql = filter or f"max_severity:>='{severity_min}'"
    resp = _client("detects").query_detects(
        parameters={"filter": fql, "limit": min(limit, 500), "sort": sort}
    )
    if not _ok(resp):
        return {"error": _err(resp)}
    ids = _resources(resp)
    if not ids:
        return {"detections": []}
    det = _client("detects").get_detect_summaries(ids=ids)
    if not _ok(det):
        return {"error": f"summaries: {_err(det)}"}
    return {"count": len(_resources(det)), "detections": _clip(_resources(det), limit)}


def get_detection(detection_id: str) -> dict:
    det = _client("detects").get_detect_summaries(ids=[detection_id])
    if not _ok(det):
        return {"error": _err(det)}
    res = _resources(det)
    return {"detection": res[0] if res else None}


def list_alerts(filter: str = "", limit: int = 25,
                sort: str = "created_timestamp|desc") -> dict:
    resp = _client("alerts").query_alerts_v2(
        parameters={"filter": filter, "limit": min(limit, 500), "sort": sort}
    )
    if not _ok(resp):
        return {"error": _err(resp)}
    ids = _resources(resp)
    if not ids:
        return {"alerts": []}
    det = _client("alerts").get_alerts_v2(ids=ids)
    if not _ok(det):
        return {"error": f"details: {_err(det)}"}
    return {"count": len(_resources(det)), "alerts": _clip(_resources(det), limit)}


def get_alert(alert_id: str) -> dict:
    det = _client("alerts").get_alerts_v2(ids=[alert_id])
    if not _ok(det):
        return {"error": _err(det)}
    res = _resources(det)
    return {"alert": res[0] if res else None}


def list_hosts(filter: str = "", limit: int = 25) -> dict:
    resp = _client("hosts").query_devices_by_filter(
        parameters={"filter": filter, "limit": min(limit, 500)}
    )
    if not _ok(resp):
        return {"error": _err(resp)}
    ids = _resources(resp)
    if not ids:
        return {"hosts": []}
    det = _client("hosts").get_device_details(ids=ids)
    if not _ok(det):
        return {"error": f"details: {_err(det)}"}
    return {"count": len(_resources(det)), "hosts": _clip(_resources(det), limit)}


def get_host(hostname: str = "", device_id: str = "") -> dict:
    if device_id:
        det = _client("hosts").get_device_details(ids=[device_id])
        if not _ok(det):
            return {"error": _err(det)}
        res = _resources(det)
        return {"host": res[0] if res else None}
    if hostname:
        q = _client("hosts").query_devices_by_filter(
            parameters={"filter": f"hostname:'{hostname}'", "limit": 50}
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
        return {"host": res[0] if res else None}
    return {"error": "Provide hostname or device_id"}


def list_incidents(filter: str = "", limit: int = 25,
                   sort: str = "modified_timestamp|desc") -> dict:
    resp = _client("incidents").query_incidents(
        parameters={"filter": filter, "limit": min(limit, 500), "sort": sort}
    )
    if not _ok(resp):
        return {"error": _err(resp)}
    ids = _resources(resp)
    if not ids:
        return {"incidents": []}
    det = _client("incidents").get_incidents(ids=ids)
    if not _ok(det):
        return {"error": f"details: {_err(det)}"}
    return {"count": len(_resources(det)), "incidents": _clip(_resources(det), limit)}


def get_incident(incident_id: str) -> dict:
    det = _client("incidents").get_incidents(ids=[incident_id])
    if not _ok(det):
        return {"error": _err(det)}
    res = _resources(det)
    return {"incident": res[0] if res else None}


def lookup_ioc(indicator: str, indicator_type: str = "ip_address") -> dict:
    resp = _client("intel").query_intel_indicator_entities(
        parameters={"filter": f"indicator:'{indicator}'+type:'{indicator_type}'", "limit": 50}
    )
    if not _ok(resp):
        return {"error": _err(resp)}
    ids = _resources(resp)
    if not ids:
        return {"indicators": [], "note": "No matching indicators found"}
    det = _client("intel").get_indicator_entities(ids=ids)
    if not _ok(det):
        return {"error": f"details: {_err(det)}"}
    return {"count": len(_resources(det)), "indicators": _clip(_resources(det), 25)}


def query_logscale(query: str, repo: str = "samples", limit: int = 100) -> dict:
    """Run a LogScale / NG-SIEM query (needs a LogScale API token, not the OAuth client)."""
    import requests

    url = os.environ.get("FALCON_LOGSCALE_URL")
    token = os.environ.get("FALCON_LOGSCALE_TOKEN")
    if not url or not token:
        return {"error": "FALCON_LOGSCALE_URL / FALCON_LOGSCALE_TOKEN not set in .env"}
    base = url.rstrip("/")
    endpoint = f"{base}/api/v1/repositories/{repo}/query"
    body = {
        "queryString": query,
        "from": int(time.time() * 1000) - 24 * 3600 * 1000,
        "to": int(time.time() * 1000),
        "limit": min(limit, 1000),
    }
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
    try:
        r = requests.post(endpoint, json=body, headers=headers, timeout=60)
    except Exception as e:
        return {"error": f"request failed: {e}"}
    if r.status_code != 200:
        return {"error": f"LogScale HTTP {r.status_code}: {r.text[:300]}"}
    data = r.json()
    events = data.get("events") or data.get("records") or (data.get("data") or {}).get("events") or []
    return {"count": len(events), "events": _clip(events, limit)}
