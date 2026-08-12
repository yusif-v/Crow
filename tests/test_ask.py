import unittest
from unittest import mock
import core


class AskTest(unittest.TestCase):
    @mock.patch("core.os.environ.get", return_value=None)
    def test_ask_success(self, _env):
        with mock.patch("llm.OllamaClient") as MClient, \
             mock.patch("llm.pick_function", return_value={"function": "list_hosts", "args": {"limit": 1}}) as mp, \
             mock.patch("llm.summarize", return_value="narrative") as ms, \
             mock.patch("core._client") as mclient:
            client = MClient.return_value
            mclient("hosts").query_devices_by_filter.return_value = {"status_code": 200, "body": {"resources": ["id1"]}}
            mclient("hosts").get_device_details.return_value = {"status_code": 200, "body": {"resources": [{"hostname": "h"}]}}
            out = core.ask("list hosts")
            self.assertEqual(out["function"], "list_hosts")
            self.assertEqual(out["ollama_ok"], True)
            self.assertEqual(out["narrative"], "narrative")

    @mock.patch("core.os.environ.get", return_value=None)
    def test_ask_fallback_when_ollama_down(self, _env):
        with mock.patch("llm.OllamaClient") as MClient, \
             mock.patch("llm.pick_function", return_value=None) as mp:
            MClient.side_effect = Exception("down")
            out = core.ask("anything")
            self.assertEqual(out["ollama_ok"], False)
            self.assertIn("result", out)
            self.assertIn("notice", out)


if __name__ == "__main__":
    unittest.main()
