"""Optional DeepSeek JSON synthesis. Disabled unless DEEPSEEK_API_KEY is configured."""
from __future__ import annotations

import json
import os
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener


class LLMError(RuntimeError):
    pass


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def is_configured() -> bool:
    return bool(os.environ.get("DEEPSEEK_API_KEY", "").strip())


def model_name() -> str:
    return os.environ.get("CO2PR_LLM_MODEL", "deepseek-chat").strip() or "deepseek-chat"


def complete_json(messages: list[dict], timeout: int = 90) -> dict:
    key = os.environ.get("DEEPSEEK_API_KEY", "").strip()
    if not key:
        raise LLMError("DEEPSEEK_API_KEY not configured")
    payload = {
        "model": model_name(),
        "temperature": 0,
        "max_tokens": 1800,
        "messages": messages,
    }
    req = Request(
        "https://api.deepseek.com/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + key},
    )
    try:
        with build_opener(NoRedirect()).open(req, timeout=timeout) as response:
            if response.status != 200:
                raise LLMError(f"provider_status_{response.status}")
            body = json.loads(response.read(2 * 1024 * 1024))
    except HTTPError as exc:
        raise LLMError(f"http_{exc.code}") from None
    except (URLError, TimeoutError, OSError) as exc:
        raise LLMError("network_error") from exc
    try:
        content = body["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError):
        raise LLMError("unexpected_provider_response") from None
    if not isinstance(content, str) or not content.strip():
        raise LLMError("empty_provider_response")
    text = content.strip()
    if text.startswith(chr(96) * 3):
        text = text.strip(chr(96))
        if text.startswith("json"):
            text = text[4:]
        text = text.strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        raise LLMError("provider_returned_non_json") from None
