import os
import requests


class OllamaUnavailable(Exception):
    """Raised when the local Ollama server is unreachable or errors."""


class OllamaClient:
    def __init__(self, url: str, model: str, timeout: float = 60.0):
        self.url = url.rstrip("/")
        self.model = model
        self.timeout = timeout

    def _post(self, path: str, body: dict) -> requests.Response:
        return requests.post(f"{self.url}{path}", json=body, timeout=self.timeout)

    def is_available(self) -> bool:
        try:
            self._post("/api/tags", {})
            return True
        except Exception:
            return False

    def chat(self, prompt: str, tools: list | None = None, format: str | None = None) -> str:
        body = {"model": self.model, "messages": [{"role": "user", "content": prompt}], "stream": False}
        if tools is not None:
            body["tools"] = tools
        if format is not None:
            body["format"] = format
        try:
            resp = self._post("/api/chat", body)
        except Exception as e:
            raise OllamaUnavailable(f"Ollama unreachable: {e}") from e
        if resp.status_code != 200:
            raise OllamaUnavailable(f"Ollama HTTP {resp.status_code}: {str(resp.text)[:300]}")
        data = resp.json()
        return (data.get("message") or {}).get("content", "")
