import unittest
from unittest import mock
import cli


class CLIAskTest(unittest.TestCase):
    @mock.patch("core.ask")
    def test_ask_prints_narrative(self, m_ask):
        m_ask.return_value = {
            "question": "q", "function": "list_hosts", "args": {"limit": 1},
            "result": {"hosts": [{"hostname": "h"}]}, "narrative": "One host.",
            "ollama_ok": True,
        }
        with mock.patch("sys.stdout") as m_out:
            cli.main(["ask", "list hosts"])
        calls = "".join(str(c) for c in m_out.write.call_args_list)
        self.assertIn("list_hosts", calls)
        self.assertIn("One host.", calls)

    @mock.patch("core.ask")
    def test_ask_json(self, m_ask):
        m_ask.return_value = {"question": "q", "ollama_ok": True, "function": "x", "args": {}, "result": {}, "narrative": None}
        with mock.patch("sys.stdout") as m_out:
            cli.main(["ask", "q", "--json"])
        self.assertIn('"ollama_ok"', "".join(str(c) for c in m_out.write.call_args_list))

    @mock.patch("core.list_detections")
    def test_detections_pretty(self, m_list):
        m_list.return_value = {"count": 1, "detections": [{
            "detection_id": "019ff670a1f", "severity_name": "Critical",
            "status": "new", "tactic": "Exfiltration", "hostname": "web01",
        }]}
        with mock.patch("sys.stdout") as m_out:
            cli.main(["detections", "--severity-min", "4"])
        calls = "".join(str(c) for c in m_out.write.call_args_list)
        self.assertIn("web01", calls)
        self.assertIn("Detections", calls)


if __name__ == "__main__":
    unittest.main()
