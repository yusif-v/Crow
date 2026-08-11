#!/usr/bin/env python3
"""
Crow — local CrowdStrike / Falcon read-only assistant (MCP server).
Internal codename: Huginn.

Speaks the Model Context Protocol so it can be wired into any MCP-capable client
(Claude Code, Cursor, Zed, a custom agent, or any LLM harness).
Every tool is READ-ONLY. The shared read-only logic lives
in core.py (also used by cli.py) so the two front-ends never diverge.

Run:
    ./.venv/bin/python server.py            # stdio MCP server (any MCP client)
    ./.venv/bin/python server.py --version  # print codename + version
    ./.venv/bin/python server.py --selftest # list tools + optional live auth ping
"""

import argparse

import core
from mcp.server.fastmcp import FastMCP


def main():
    parser = argparse.ArgumentParser(description="Crow (Huginn) Falcon MCP server")
    parser.add_argument("--version", action="store_true", help="print codename + version and exit")
    parser.add_argument("--selftest", action="store_true", help="list tools + optional live auth ping")
    args = parser.parse_args()

    if args.version:
        print(f"Crow (codename: {core.CODENAME}) v{core.VERSION}")
        return

    app = FastMCP("crow")

    @app.tool()
    def crow_list_detections(
        filter: str = "", severity_min: int = 3, limit: int = 25, sort: str = "last_behavior|desc"
    ) -> dict:
        """List CrowdStrike detections.

        Args:
            filter: FQL filter, e.g. "severity_name:'High'" or "status:'new'".
            severity_min: minimum numeric severity (1-5) to include.
            limit: max number of detections to return.
            sort: sort field, e.g. 'last_behavior|desc'.
        Returns: list of detection summaries with id, severity, tactic, etc.
        """
        return core.list_detections(filter, severity_min, limit, sort)

    @app.tool()
    def crow_get_detection(detection_id: str) -> dict:
        """Get full detail for a single detection by its ID."""
        return core.get_detection(detection_id)

    @app.tool()
    def crow_list_alerts(filter: str = "", limit: int = 25, sort: str = "created_timestamp|desc") -> dict:
        """List CrowdStrike alerts.

        Args:
            filter: FQL filter, e.g. "severity:'High'".
            limit: max number of alerts.
            sort: sort field, e.g. 'created_timestamp|desc'.
        """
        return core.list_alerts(filter, limit, sort)

    @app.tool()
    def crow_get_alert(alert_id: str) -> dict:
        """Get full detail for a single alert by its ID."""
        return core.get_alert(alert_id)

    @app.tool()
    def crow_list_hosts(filter: str = "", limit: int = 25) -> dict:
        """List/search hosts (devices).

        Args:
            filter: FQL filter, e.g. "hostname:'web*'" or "platform_name:'Windows'".
            limit: max number of hosts.
        """
        return core.list_hosts(filter, limit)

    @app.tool()
    def crow_get_host(hostname: str = "", device_id: str = "") -> dict:
        """Get a host by hostname or device ID."""
        return core.get_host(hostname, device_id)

    @app.tool()
    def crow_list_incidents(filter: str = "", limit: int = 25, sort: str = "modified_timestamp|desc") -> dict:
        """List incidents.

        Args:
            filter: FQL filter, e.g. "severity:'High'".
            limit: max number of incidents.
            sort: sort field, e.g. 'modified_timestamp|desc'.
        """
        return core.list_incidents(filter, limit, sort)

    @app.tool()
    def crow_get_incident(incident_id: str) -> dict:
        """Get full detail for a single incident by its ID."""
        return core.get_incident(incident_id)

    @app.tool()
    def crow_lookup_ioc(indicator: str, indicator_type: str = "ip_address") -> dict:
        """Look up an indicator of compromise (IOC) via Falcon X Intel.

        Args:
            indicator: the value, e.g. '8.8.8.8' or a domain/hash.
            indicator_type: 'ip_address', 'domain', 'md5', 'sha256', etc.
        Returns: matching intel indicator entities (actor, reports, malwares).
        """
        return core.lookup_ioc(indicator, indicator_type)

    @app.tool()
    def crow_query_logscale(query: str, repo: str = "samples", limit: int = 100) -> dict:
        """Run a LogScale / NG-SIEM query (LogScale API token required).

        Args:
            query: LogScale query language string, e.g. '#event_simpleName=ProcessRollup2'.
            repo: repository name (default 'samples').
            limit: max events to return.
        Requires FALCON_LOGSCALE_URL and FALCON_LOGSCALE_TOKEN in .env. Note: NG-SIEM
        uses a *LogScale* API token (Settings > NG-SIEM > API tokens), not the Falcon
        OAuth client. The query hits the LogScale cluster directly.
        """
        return core.query_logscale(query, repo, limit)

    if args.selftest:
        print(f"Crow (codename: {core.CODENAME}) v{core.VERSION}")
        print("Registered tools:")
        for name in [
            "crow_list_detections", "crow_get_detection", "crow_list_alerts",
            "crow_get_alert", "crow_list_hosts", "crow_get_host", "crow_list_incidents",
            "crow_get_incident", "crow_lookup_ioc", "crow_query_logscale",
        ]:
            print("  -", name)
        # Optional live connectivity check (read-only).
        client_id = core.os.environ.get("FALCON_CLIENT_ID")
        if client_id and client_id != "replace_me":
            try:
                p = core._client("alerts").query_alerts_v2(parameters={"limit": 1})
                print("Live auth ping:", "OK" if core._ok(p) else f"FAIL {core._err(p)}")
            except Exception as e:
                print("Live auth ping:", "ERROR", e)
        else:
            print("Live auth ping: skipped (no credentials in .env)")
        return

    app.run()


if __name__ == "__main__":
    main()
