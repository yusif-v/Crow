import unittest
from unittest import mock
import json
from llm import pick_function, summarize, build_tools_schema


class LLMFlowTest(unittest.TestCase):
    def test_build_tools_schema_has_nine(self):
        schema = build_tools_schema()
        self.assertEqual(len(schema), 11)
        self.assertEqual(schema[0]["function"]["name"], "list_detections")

    def test_pick_function_parses_json(self):
        client = mock.Mock()
        client.chat.return_value = json.dumps({"function": "list_hosts", "args": {"limit": 10}})
        picked = pick_function(client, "windows hosts")
        self.assertEqual(picked, {"function": "list_hosts", "args": {"limit": 10}})

    def test_pick_function_none_on_bad_json(self):
        client = mock.Mock()
        client.chat.return_value = "not json at all"
        self.assertIsNone(pick_function(client, "q"))

    def test_pick_function_retries_without_tools_on_bad_json(self):
        client = mock.Mock()
        client.chat.side_effect = [
            '{"function": "list_hosts", "args": {"limit": 10}}}}',  # malformed (LFM native tool-call conflict)
            '{"function": "list_hosts", "args": {"limit": 10}}',
        ]
        picked = pick_function(client, "windows hosts")
        self.assertEqual(picked, {"function": "list_hosts", "args": {"limit": 10}})
        self.assertEqual(client.chat.call_count, 2)
        first_kw = client.chat.call_args_list[0].kwargs
        second_kw = client.chat.call_args_list[1].kwargs
        self.assertIn("tools", first_kw)
        self.assertNotIn("tools", second_kw)
        self.assertEqual(second_kw.get("format"), "json")

    def test_pick_function_no_tools_retry_when_first_succeeds(self):
        client = mock.Mock()
        client.chat.return_value = '{"function": "list_alerts", "args": {"limit": 5}}'
        picked = pick_function(client, "recent alerts")
        self.assertEqual(picked, {"function": "list_alerts", "args": {"limit": 5}})
        self.assertEqual(client.chat.call_count, 1)

    def test_summarize_returns_text(self):
        client = mock.Mock()
        client.chat.return_value = "Two critical detections."
        out = summarize(client, "whats new", {"count": 2, "detections": []})
        self.assertEqual(out, "Two critical detections.")


if __name__ == "__main__":
    unittest.main()
