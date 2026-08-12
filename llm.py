import os
import json
import requests
import funcs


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


def build_tools_schema() -> list:
    tools = []
    for entry in funcs.FUNCTION_REGISTRY:
        props = {n: {"type": "string"} for n in entry["parameters"]}
        tools.append({
            "type": "function",
            "function": {
                "name": entry["name"],
                "description": entry["description"],
                "parameters": {
                    "type": "object",
                    "properties": props,
                },
            },
        })
    return tools


def _registry_hint() -> str:
    lines = []
    for e in funcs.FUNCTION_REGISTRY:
        lines.append(f"- {e['name']}: {e['description']} example: {e['example']}")
    return "\n".join(lines)


def _parse_pick(raw: str) -> dict | None:
    try:
        data = json.loads(raw)
        fn = data.get("function")
        args = data.get("args") or {}
        if fn not in [e["name"] for e in funcs.FUNCTION_REGISTRY]:
            return None
        return {"function": fn, "args": args}
    except (ValueError, TypeError, AttributeError):
        return None


def pick_function(client, question: str) -> dict | None:
    prompt = (
        "You translate a security question into one Crow function call.\n"
        f"Question: {question}\n\nAvailable functions:\n{_registry_hint()}\n\n"
        'Reply with ONLY JSON: {"function": "<name>", "args": {<params>}}'
    )
    # First attempt with native tool-calling. Some models (e.g. Liquid LFM)
    # emit their own tool-call syntax that conflicts with Ollama's JSON
    # formatter, producing malformed JSON — retry with format-only JSON.
    attempts = [
        {"tools": build_tools_schema(), "format": "json"},
        {"format": "json"},
    ]
    for kwargs in attempts:
        try:
            raw = client.chat(prompt, **kwargs)
        except Exception:
            continue
        picked = _parse_pick(raw)
        if picked is not None:
            return picked
    return None


def summarize(client, question: str, result: dict) -> str:
    prompt = (
        f"Question: {question}\n\nCrow fetched this result from CrowdStrike Falcon:\n"
        f"{json.dumps(result, default=str)[:4000]}\n\n"
        "Write a short, factual security summary (3-6 sentences). "
        "If the result is an error or empty, say so plainly."
    )
    try:
        return client.chat(prompt).strip()
    except Exception:
        return ""
