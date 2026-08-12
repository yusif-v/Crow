import unittest
from unittest import mock
import json
from llm import OllamaClient, OllamaUnavailable


class OllamaClientTest(unittest.TestCase):
    def _client(self, status=200, payload=None):
        client = OllamaClient(url="http://localhost:11434", model="lfm2.5-2.6b")
        resp = mock.Mock()
        resp.status_code = status
        resp.json.return_value = payload or {"message": {"content": "hello"}}
        mock_post = mock.Mock(return_value=resp)
        client._post = mock_post
        return client, mock_post

    def test_is_available_true(self):
        client, _ = self._client()
        self.assertTrue(client.is_available())

    def test_is_available_false_on_error(self):
        client = OllamaClient(url="http://localhost:11434", model="m")
        with mock.patch("requests.post", side_effect=OllamaUnavailable("down")):
            self.assertFalse(client.is_available())

    def test_chat_returns_content(self):
        client, _ = self._client(payload={"message": {"content": "narrative"}})
        self.assertEqual(client.chat("q"), "narrative")

    def test_chat_disables_streaming(self):
        client, mock_post = self._client()
        client.chat("q")
        body = mock_post.call_args.args[1]
        self.assertIs(body["stream"], False)

    def test_chat_raises_on_http_error(self):
        client, _ = self._client(status=500)
        with self.assertRaises(OllamaUnavailable):
            client.chat("q")

    def test_chat_raises_on_network_error(self):
        client = OllamaClient(url="http://localhost:11434", model="m")
        with mock.patch("requests.post", side_effect=Exception("conn refused")):
            with self.assertRaises(OllamaUnavailable):
                client.chat("q")


if __name__ == "__main__":
    unittest.main()
