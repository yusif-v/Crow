import unittest
from unittest import mock
import json
from llm import pick_function, summarize, build_tools_schema


class LLMFlowTest(unittest.TestCase):
    def test_build_tools_schema_has_nine(self):
        schema = build_tools_schema()
        self.assertEqual(len(schema), 9)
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

    def test_summarize_returns_text(self):
        client = mock.Mock()
        client.chat.return_value = "Two critical detections."
        out = summarize(client, "whats new", {"count": 2, "detections": []})
        self.assertEqual(out, "Two critical detections.")


if __name__ == "__main__":
    unittest.main()
