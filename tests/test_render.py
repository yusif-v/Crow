import io
import unittest

from rich.console import Console

import render


def render_text(renderable, width=120):
    out = io.StringIO()
    console = Console(file=out, width=width, color_system=None)
    console.print(renderable)
    return out.getvalue()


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

    def test_vulnerability_card(self):
        d = {"vulnerability": {
            "cve_id": "CVE-2024-1234", "severity": "CRITICAL", "base_score": 9.8,
            "exploit_status": "Actively exploited", "status": "open",
            "hostname": "web01", "platform_name": "Windows",
            "product_name_version": ["OpenSSL 1.1.1"],
        }}
        text = render_text(render.render_vulnerability(d))
        self.assertIn("CVE-2024-1234", text)
        self.assertIn("OpenSSL 1.1.1", text)

    def test_ioc_card(self):
        d = {"indicators": [{
            "indicator": "8.8.8.8", "type": "ip_address",
            "malicious_confidence": 85, "actors": ["PUNCHBUGGY"],
            "reports": ["irc_payload"], "published_date": "2024-03-11T00:00:00Z",
            "first_seen": "2024-01-02T08:00:00Z",
        }]}
        text = render_text(render.render_ioc(d))
        self.assertIn("8.8.8.8", text)
        self.assertIn("PUNCHBUGGY", text)

    def test_ioc_none(self):
        text = render_text(render.render_ioc({"indicators": []}))
        self.assertIn("(none)", text)

    def test_detection_none_with_note(self):
        text = render_text(render.render_detection({"detection": None, "note": "No detection found with id 'x'"}))
        self.assertIn("(none)", text)
        self.assertIn("No detection found", text)

    def test_ioc_none_with_note(self):
        text = render_text(render.render_ioc({"indicators": [], "note": "No matching indicators found"}))
        self.assertIn("No matching indicators found", text)

    def test_host_disambiguation(self):
        d = {"host": {"device_id": "1", "hostname": "web01"},
             "hosts": [{"device_id": "1", "hostname": "web01"}, {"device_id": "2", "hostname": "web01-old"}],
             "note": "2 devices match hostname 'web01'"}
        text = render_text(render.render_host(d))
        self.assertIn("web01", text)
        self.assertIn("web01-old", text)
        self.assertIn("Other matching devices", text)
        self.assertIn("2 devices match", text)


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

    def test_vulnerabilities_table(self):
        d = {"count": 1, "vulnerabilities": [{
            "cve_id": "CVE-2024-1234", "severity": "CRITICAL", "base_score": 9.8,
            "status": "open", "hostname": "web01", "exploit_status": "Actively exploited",
        }]}
        text = render_text(render.render_vulnerabilities(d))
        self.assertIn("Vulnerabilities (1)", text)
        self.assertIn("CVE-2024-1234", text)
        self.assertIn("web01", text)

    def test_empty_list_shows_none(self):
        text = render_text(render.render_detections({"detections": []}))
        self.assertIn("Detections", text)
        self.assertIn("(none)", text)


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


if __name__ == "__main__":
    unittest.main()
