#!/usr/bin/env python3
"""
Crow — shared read-only Falcon logic (codename: Huginn).

Imported by both the MCP server (server.py) and the CLI (cli.py) so the two
front-ends never diverge. Every function here is READ-ONLY. Credentials come
from a local, chmod-600 .env file (loaded via python-dotenv).
"""

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent / ".env")

# --- Identity -----------------------------------------------------------
CODENAME = "Huginn"
VERSION = "0.1.1"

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
    det = _client("alerts").get_alerts_v2(composite_ids=ids)
    if not _ok(det):
        return {"error": f"details: {_err(det)}"}
    return {"count": len(_resources(det)), "alerts": _clip(_resources(det), limit)}


def get_alert(alert_id: str) -> dict:
    det = _client("alerts").get_alerts_v2(composite_ids=[alert_id])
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
