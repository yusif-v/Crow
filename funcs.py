import core

FUNCTION_REGISTRY = [
    {
        "name": "list_detections",
        "description": "List CrowdStrike detections (from the unified Alerts API).",
        "parameters": {
            "filter": {"type": "str", "default": ""},
            "severity_min": {"type": "int", "default": 3},
            "limit": {"type": "int", "default": 25},
            "sort": {"type": "str", "default": "created_timestamp|desc"},
        },
        "example": 'list_detections(severity_min=4, limit=10)',
    },
    {
        "name": "get_detection",
        "description": "Get full detail for a single detection by its detection_id.",
        "parameters": {"detection_id": {"type": "str"}},
        "example": "get_detection(detection_id='019ff670...')",
    },
    {
        "name": "list_alerts",
        "description": "List CrowdStrike alerts.",
        "parameters": {
            "filter": {"type": "str", "default": ""},
            "limit": {"type": "int", "default": 25},
            "sort": {"type": "str", "default": "created_timestamp|desc"},
        },
        "example": "list_alerts(filter=\"status:'new'\", limit=10)",
    },
    {
        "name": "get_alert",
        "description": "Get full detail for a single alert by its id or composite_id.",
        "parameters": {"alert_id": {"type": "str"}},
        "example": "get_alert(alert_id='ngsiem:...')",
    },
    {
        "name": "list_hosts",
        "description": "List/search hosts (devices).",
        "parameters": {
            "filter": {"type": "str", "default": ""},
            "limit": {"type": "int", "default": 25},
        },
        "example": "list_hosts(filter=\"platform_name:'Windows'\", limit=10)",
    },
    {
        "name": "get_host",
        "description": "Get a host by hostname or device_id.",
        "parameters": {"hostname": {"type": "str", "default": ""}, "device_id": {"type": "str", "default": ""}},
        "example": "get_host(hostname='MacBook-Pro-3.local')",
    },
    {
        "name": "list_incidents",
        "description": "List incidents (synthesized from grouped detection alerts).",
        "parameters": {
            "filter": {"type": "str", "default": ""},
            "limit": {"type": "int", "default": 25},
            "sort": {"type": "str", "default": "updated_timestamp|desc"},
        },
        "example": "list_incidents(limit=5)",
    },
    {
        "name": "get_incident",
        "description": "Get an incident by its control graph / aggregate / composite id.",
        "parameters": {"incident_id": {"type": "str"}},
        "example": "get_incident(incident_id='ctg:...')",
    },
    {
        "name": "list_vulnerabilities",
        "description": "List Spotlight vulnerabilities (CVEs found on hosts).",
        "parameters": {
            "filter": {"type": "str", "default": ""},
            "severity": {"type": "str", "default": ""},
            "limit": {"type": "int", "default": 25},
            "sort": {"type": "str", "default": "updated_timestamp|desc"},
        },
        "example": "list_vulnerabilities(severity='CRITICAL', limit=10)",
    },
    {
        "name": "get_vulnerability",
        "description": "Get full detail for a single vulnerability by its id.",
        "parameters": {"vulnerability_id": {"type": "str"}},
        "example": "get_vulnerability(vulnerability_id='...')",
    },
    {
        "name": "lookup_ioc",
        "description": "Look up an indicator of compromise via Falcon X Intel.",
        "parameters": {"indicator": {"type": "str"}, "indicator_type": {"type": "str", "default": "ip_address"}},
        "example": "lookup_ioc(indicator='8.8.8.8', indicator_type='ip_address')",
    },
]

_INT_TYPES = (int,)
_NUM = {int, float}


def validate_and_coerce(function: str, args: dict) -> tuple:
    if function not in [e["name"] for e in FUNCTION_REGISTRY]:
        raise ValueError(f"Unknown function: {function}")
    entry = next(e for e in FUNCTION_REGISTRY if e["name"] == function)
    params = entry["parameters"]
    coerced = {}
    for name, spec in params.items():
        if name in args and args[name] is not None:
            t = spec["type"]
            try:
                if t == "int":
                    coerced[name] = int(args[name])
                else:
                    coerced[name] = str(args[name])
            except (TypeError, ValueError):
                raise ValueError(f"Bad value for {function}.{name}: {args[name]!r}")
        elif "default" in spec:
            coerced[name] = spec["default"]
        else:
            raise ValueError(f"Missing required arg {function}.{name}")
    return function, coerced


def call_core(function: str, args: dict) -> dict:
    fn, coerced = validate_and_coerce(function, args)
    return getattr(core, fn)(**coerced)
