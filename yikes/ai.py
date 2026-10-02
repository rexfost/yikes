"""Talking to a free model over the openai-ish chat api.

Anything that speaks it will do. The default is openrouter because
they have actual free models, but YIKES_BASE_URL can point anywhere.
"""
from __future__ import annotations

import json
import os
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass

import httpx

DEFAULT_BASE_URL = "https://openrouter.ai/api/v1"
DEFAULT_MODEL = "qwen/qwen-2.5-coder-32b-instruct:free"


class AIError(RuntimeError):
    """Something went wrong on the way to the model."""


@dataclass
class Config:
    api_key: str
    model: str = DEFAULT_MODEL
    base_url: str = DEFAULT_BASE_URL
    timeout: float = 90.0

    @classmethod
    def from_env(cls) -> Config:
        key = os.environ.get("YIKES_API_KEY") or os.environ.get("OPENROUTER_API_KEY")
        if not key:
            raise AIError("no api key set. i need YIKES_API_KEY")
        return cls(
            api_key=key,
            model=os.environ.get("YIKES_MODEL") or DEFAULT_MODEL,
            base_url=(os.environ.get("YIKES_BASE_URL") or DEFAULT_BASE_URL).rstrip("/"),
        )


def ask(
    config: Config,
    messages: list[dict[str, str]],
    *,
    on_token: Callable[[str], None] | None = None,
) -> str:
    payload = {
        "model": config.model,
        "messages": messages,
        "temperature": 0.2,
        "stream": True,
    }
    headers = {
        "Authorization": f"Bearer {config.api_key}",
        "Content-Type": "application/json",
        "HTTP-Referer": "https://github.com/rexfost/yikes",
        "X-Title": "yikes",
    }
    url = f"{config.base_url}/chat/completions"

    try:
        with httpx.Client(timeout=httpx.Timeout(config.timeout)) as client:
            with client.stream("POST", url, json=payload, headers=headers) as response:
                if response.status_code >= 400:
                    raise AIError(f"the request failed ({response.status_code})")

                pieces: list[str] = []
                for token in _iter_tokens(response.iter_lines()):
                    pieces.append(token)
                    if on_token is not None:
                        on_token(token)

                answer = "".join(pieces).strip()
                if not answer:
                    raise AIError("the model sent back an empty answer")
                return answer
    except httpx.TimeoutException as exc:
        raise AIError(f"the model took longer than {config.timeout:.0f}s") from exc
    except httpx.RequestError as exc:
        raise AIError(f"couldn't reach {config.base_url} ({exc.__class__.__name__})") from exc


def _iter_tokens(lines: Iterable[str]) -> Iterator[str]:
    """Pull the text out of an SSE stream."""
    for line in lines:
        line = line.strip()
        if not line or line.startswith(":") or not line.startswith("data:"):
            continue
        data = line[5:].strip()
        if data == "[DONE]":
            break
        try:
            event = json.loads(data)
        except json.JSONDecodeError:
            continue
        choices = event.get("choices") or []
        if not choices:
            continue
        piece = (choices[0].get("delta") or {}).get("content")
        if piece:
            yield piece
