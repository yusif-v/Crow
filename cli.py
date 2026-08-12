#!/usr/bin/env python3
"""
Crow CLI — local CrowdStrike / Falcon read-only assistant.

Baseline CLI wrapping the shared read-only logic in core.py. All commands are
READ-ONLY. Secrets come from the Crow project .env (chmod 600).

Examples:
    ./cli.py detections --severity-min 4
    ./cli.py alerts --filter "severity:'High'" --limit 10
    ./cli.py host --hostname web01
    ./cli.py incident INC-123
    ./cli.py ioc 8.8.8.8 --type ip_address
    ./cli.py detections --json            # raw JSON for piping/jq
"""

import argparse
import json
import sys

import core


# --- Human-friendly renderers (baseline: compact, scannable) -----------
def _print_detections(d):
    rows = d.get("detections", [])
    print(f"Detections ({d.get('count', len(rows))}):")
    for r in rows:
        print(f"  - {r.get('detection_id') or r.get('id')}  sev={r.get('severity_name') or r.get('max_severity')} "
              f"status={r.get('status')}  tactic={r.get('tactic') or '-'}  technique={r.get('technique') or '-'}  "
              f"host={r.get('hostname') or '-'}")


def _print_alerts(d):
    rows = d.get("alerts", [])
    print(f"Alerts ({d.get('count', len(rows))}):")
    for r in rows:
        src = ",".join(r.get("source_ips") or []) or "-"
        print(f"  - {r.get('id')}  sev={r.get('severity_name')}  host={r.get('hostname') or '-'}  "
              f"src={src}  created={r.get('created_timestamp')}")


def _print_hosts(d):
    rows = d.get("hosts", [])
    print(f"Hosts ({d.get('count', len(rows))}):")
    for r in rows:
        print(f"  - {r.get('hostname')}  id={r.get('device_id')}  "
              f"plat={r.get('platform_name')}  ip={r.get('local_ip') or '-'}  status={r.get('status')}")


def _print_incidents(d):
    rows = d.get("incidents", [])
    print(f"Incidents ({d.get('count', len(rows))}):")
    for r in rows:
        hosts = ",".join(r.get("hostnames") or []) or "-"
        print(f"  - {r.get('incident_id')}  {r.get('name') or '-'}  sev={r.get('severity_name')}  "
              f"status={r.get('status')}  alerts={r.get('alert_count')}  hosts={hosts}")


def _print_ask(d):
    if not d.get("ollama_ok"):
        print(f"notice: {d.get('notice', 'Ollama unavailable')}", file=sys.stderr)
    if d.get("function"):
        print(f"→ {d['function']}({', '.join(f'{k}={v!r}' for k, v in (d.get('args') or {}).items())})")
    if d.get("narrative"):
        print(d["narrative"])
    elif d.get("result"):
        print(json.dumps(d.get("result"), indent=2, default=str))
    return 0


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
    "ask": _print_ask,
}


def build_parser() -> argparse.ArgumentParser:
    # Shared flags: accepted on the main parser AND every subparser, so
    # both `crow --json detections` and `crow detections --json` work.
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--json", action="store_true", default=argparse.SUPPRESS,
                        help="emit raw JSON")
    common.add_argument("--base-url", default=argparse.SUPPRESS,
                        help="override BASE_URL for this call (e.g. https://api.us-2.crowdstrike.com)")

    p = argparse.ArgumentParser(
        prog="crow",
        parents=[common],
        description="Crow — read-only Falcon CLI",
    )
    sub = p.add_subparsers(dest="cmd", required=True)

    d = sub.add_parser("detections", parents=[common], help="list detections")
    d.add_argument("--filter", default="")
    d.add_argument("--severity-min", type=int, default=3)
    d.add_argument("-l", "--limit", type=int, default=25)
    d.add_argument("--sort", default="created_timestamp|desc")

    gd = sub.add_parser("detection", parents=[common], help="get one detection by id")
    gd.add_argument("id")

    a = sub.add_parser("alerts", parents=[common], help="list alerts")
    a.add_argument("--filter", default="")
    a.add_argument("-l", "--limit", type=int, default=25)
    a.add_argument("--sort", default="created_timestamp|desc")

    ga = sub.add_parser("alert", parents=[common], help="get one alert by id")
    ga.add_argument("id")

    h = sub.add_parser("hosts", parents=[common], help="list/search hosts")
    h.add_argument("--filter", default="")
    h.add_argument("-l", "--limit", type=int, default=25)

    gh = sub.add_parser("host", parents=[common], help="get a host by hostname or id")
    gh.add_argument("--hostname", default="")
    gh.add_argument("--id", dest="device_id", default="")

    i = sub.add_parser("incidents", parents=[common], help="list incidents")
    i.add_argument("--filter", default="")
    i.add_argument("-l", "--limit", type=int, default=25)
    i.add_argument("--sort", default="updated_timestamp|desc")

    gi = sub.add_parser("incident", parents=[common], help="get one incident by id")
    gi.add_argument("id")

    io = sub.add_parser("ioc", parents=[common], help="look up an IOC via Falcon X")
    io.add_argument("indicator")
    io.add_argument("--type", dest="indicator_type", default="ip_address")

    aq = sub.add_parser("ask", parents=[common], help="ask a natural-language Falcon question (local Ollama)")
    aq.add_argument("question")
    aq.add_argument("--model", default=None, help="Ollama model (default: $OLLAMA_MODEL or LFM2.5-2.6B)")
    aq.add_argument("--ollama-url", default=None, help="Ollama base URL (default: $OLLAMA_URL or http://localhost:11434)")

    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    base_url = getattr(args, "base_url", None)
    if base_url:
        import os
        os.environ["BASE_URL"] = base_url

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
        elif args.cmd == "ask":
            res = core.ask(args.question, model=args.model, ollama_url=args.ollama_url)
        else:
            return 2
    except Exception as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 1

    if getattr(args, "json", False):
        print(json.dumps(res, indent=2, default=str))
        return 1 if "error" in res else 0

    if "error" in res:
        print(f"ERROR: {res['error']}", file=sys.stderr)
        return 1

    renderer = RENDERERS.get(args.cmd)
    if renderer:
        renderer(res)
        return 0
    return _print_generic(args.cmd, res)


if __name__ == "__main__":
    raise SystemExit(main())
