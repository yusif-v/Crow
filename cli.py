#!/usr/bin/env python3
"""
Crow CLI — local CrowdStrike / Falcon read-only assistant (codename: Huginn).

Baseline CLI wrapping the shared read-only logic in core.py. All commands are
READ-ONLY. Secrets come from the Crow project .env (chmod 600).

Examples:
    ./cli.py detections --severity-min 4
    ./cli.py alerts --filter "severity:'High'" --limit 10
    ./cli.py host --hostname web01
    ./cli.py incident INC-123
    ./cli.py ioc 8.8.8.8 --type ip_address
    ./cli.py logscale "#event_simpleName=ProcessRollup2" --repo samples
    ./cli.py detections --json            # raw JSON for piping/jq
"""

import argparse
import json
import sys

import core


# --- Human-friendly renderers (baseline: compact, scannable) -----------
def _sev(v):
    return v


def _print_detections(d):
    rows = d.get("detections", [])
    print(f"Detections ({d.get('count', len(rows))}):")
    for r in rows:
        print(f"  - {r.get('detection_id') or r.get('id')}  sev={r.get('max_severity')} "
              f"tactic={r.get('tactic')}  behavior={r.get('behavior')}")


def _print_alerts(d):
    rows = d.get("alerts", [])
    print(f"Alerts ({d.get('count', len(rows))}):")
    for r in rows:
        print(f"  - {r.get('id')}  sev={r.get('severity')}  "
              f"created={r.get('created_timestamp')}")


def _print_hosts(d):
    rows = d.get("hosts", [])
    print(f"Hosts ({d.get('count', len(rows))}):")
    for r in rows:
        print(f"  - {r.get('hostname')}  id={r.get('device_id')}  "
              f"plat={r.get('platform_name')}  status={r.get('status')}")


def _print_incidents(d):
    rows = d.get("incidents", [])
    print(f"Incidents ({d.get('count', len(rows))}):")
    for r in rows:
        print(f"  - {r.get('incident_id')}  name={r.get('name')}  "
              f"sev={r.get('severity')}  status={r.get('status')}")


def _print_generic(label, d):
    if "error" in d:
        print(f"ERROR: {d['error']}", file=sys.stderr)
        return 1
    # Fall back to printing the first list-like key, else the dict.
    for k, v in d.items():
        if isinstance(v, list) and v:
            print(f"{label} ({d.get('count', len(v))}):")
            for item in v[:25]:
                print(f"  - {json.dumps(item)[:200]}")
            return 0
    print(json.dumps(d, indent=2, default=str)[:4000])
    return 0


RENDERERS = {
    "detections": _print_detections,
    "alerts": _print_alerts,
    "hosts": _print_hosts,
    "incidents": _print_incidents,
}


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="crow",
        description=f"Crow (codename: {core.CODENAME}) — read-only Falcon CLI",
    )
    p.add_argument("--json", action="store_true", help="emit raw JSON")
    p.add_argument("--cloud", default=None,
                   help="override FALCON_CLOUD (us-1/us-2/eu-1/us-gov-1/auto)")
    sub = p.add_subparsers(dest="cmd", required=True)

    d = sub.add_parser("detections", help="list detections")
    d.add_argument("--filter", default="")
    d.add_argument("--severity-min", type=int, default=3)
    d.add_argument("-l", "--limit", type=int, default=25)
    d.add_argument("--sort", default="last_behavior|desc")

    gd = sub.add_parser("detection", help="get one detection by id")
    gd.add_argument("id")

    a = sub.add_parser("alerts", help="list alerts")
    a.add_argument("--filter", default="")
    a.add_argument("-l", "--limit", type=int, default=25)
    a.add_argument("--sort", default="created_timestamp|desc")

    ga = sub.add_parser("alert", help="get one alert by id")
    ga.add_argument("id")

    h = sub.add_parser("hosts", help="list/search hosts")
    h.add_argument("--filter", default="")
    h.add_argument("-l", "--limit", type=int, default=25)

    gh = sub.add_parser("host", help="get a host by hostname or id")
    gh.add_argument("--hostname", default="")
    gh.add_argument("--id", dest="device_id", default="")

    i = sub.add_parser("incidents", help="list incidents")
    i.add_argument("--filter", default="")
    i.add_argument("-l", "--limit", type=int, default=25)
    i.add_argument("--sort", default="modified_timestamp|desc")

    gi = sub.add_parser("incident", help="get one incident by id")
    gi.add_argument("id")

    io = sub.add_parser("ioc", help="look up an IOC via Falcon X")
    io.add_argument("indicator")
    io.add_argument("--type", dest="indicator_type", default="ip_address")

    ls = sub.add_parser("logscale", help="run a LogScale / NG-SIEM query")
    ls.add_argument("query")
    ls.add_argument("--repo", default="samples")
    ls.add_argument("-l", "--limit", type=int, default=100)

    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    if args.cloud:
        import os
        os.environ["FALCON_CLOUD"] = args.cloud

    try:
        if args.cmd == "detections":
            res = core.list_detections(args.filter, args.severity_min, args.limit, args.sort)
        elif args.cmd == "detection":
            res = core.get_detection(args.id)
        elif args.cmd == "alerts":
            res = core.list_alerts(args.filter, args.limit, args.sort)
        elif args.cmd == "alert":
            res = core.get_alert(args.id)
        elif args.cmd == "hosts":
            res = core.list_hosts(args.filter, args.limit)
        elif args.cmd == "host":
            res = core.get_host(args.hostname, args.device_id)
        elif args.cmd == "incidents":
            res = core.list_incidents(args.filter, args.limit, args.sort)
        elif args.cmd == "incident":
            res = core.get_incident(args.id)
        elif args.cmd == "ioc":
            res = core.lookup_ioc(args.indicator, args.indicator_type)
        elif args.cmd == "logscale":
            res = core.query_logscale(args.query, args.repo, args.limit)
        else:
            return 2
    except Exception as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(res, indent=2, default=str))
        return 1 if "error" in res else 0

    if "error" in res:
        print(f"ERROR: {res['error']}", file=sys.stderr)
        return 1

    renderer = RENDERERS.get(args.cmd if args.cmd in RENDERERS else None)
    if renderer and args.cmd in ("detections", "alerts", "hosts", "incidents"):
        renderer(res)
        return 0
    return _print_generic(args.cmd, res)


if __name__ == "__main__":
    raise SystemExit(main())
