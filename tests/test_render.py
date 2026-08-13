import io
import unittest

from rich.console import Console

import render


def render_text(renderable, width=120):
    out = io.StringIO()
    console = Console(file=out, width=width, color_system=None)
    console.print(renderable)
    return out.getvalue()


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

    def test_empty_list_shows_none(self):
        text = render_text(render.render_detections({"detections": []}))
        self.assertIn("Detections", text)
        self.assertIn("(none)", text)


if __name__ == "__main__":
    unittest.main()
