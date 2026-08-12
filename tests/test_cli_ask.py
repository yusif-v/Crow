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


if __name__ == "__main__":
    unittest.main()
