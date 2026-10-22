"""Talking to whatever free model you point it at.

Anything that speaks the OpenAI chat completions API will do. The
default is OpenRouter because they have actual free models, but you
can aim YIKES_BASE_URL at groq, together, a local llama.cpp server,
whatever.
"""
from __future__ import annotations

import json
import os
import time
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass

import httpx

DEFAULT_BASE_URL = "https://openrouter.ai/api/v1"
DEFAULT_MODEL = "qwen/qwen-2.5-coder-32b-instruct:free"


class AIError(RuntimeError):
    """Something went wrong on the way to the model."""

    def __init__(self, message: str, *, retryable: bool = False) -> None:
        super().__init__(message)
        self.retryable = retryable


@dataclass
class Config:
    api_key: str
    model: str = DEFAULT_MODEL
    base_url: str = DEFAULT_BASE_URL
    timeout: float = 90.0

    @classmethod
    def from_env(cls, model: str | None = None) -> Config | None:
        key = os.environ.get("YIKES_API_KEY") or os.environ.get("OPENROUTER_API_KEY")
        if not key:
            return None
        return cls(
            api_key=key,
            model=model or os.environ.get("YIKES_MODEL") or DEFAULT_MODEL,
            base_url=(os.environ.get("YIKES_BASE_URL") or DEFAULT_BASE_URL).rstrip("/"),
            timeout=_float_env("YIKES_TIMEOUT", 90.0),
        )


def ask(
    config: Config,
    messages: list[dict[str, str]],
    *,
    on_token: Callable[[str], None] | None = None,
    transport: httpx.BaseTransport | None = None,
) -> str:
    """Ask the model and return the full answer.

    Retries a couple of times on 429s and provider hiccups, but only if
    nothing has been streamed yet.
    """
    attempts = 3
    for attempt in range(1, attempts + 1):
        emitted: list[str] = []
        try:
            return _ask_once(config, messages, on_token, emitted, transport)
        except AIError as exc:
            if emitted or not exc.retryable or attempt == attempts:
                raise
            time.sleep(1.5 * attempt)
    raise AssertionError("unreachable")


def _ask_once(
    config: Config,
    messages: list[dict[str, str]],
    on_token: Callable[[str], None] | None,
    emitted: list[str],
    transport: httpx.BaseTransport | None,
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
        with (
            httpx.Client(timeout=httpx.Timeout(config.timeout), transport=transport) as client,
            client.stream("POST", url, json=payload, headers=headers) as response,
        ):
            if response.status_code >= 400:
                body = response.read().decode("utf-8", "replace")
                raise _http_error(response.status_code, body)

            pieces: list[str] = []
            for token in _iter_tokens(response.iter_lines()):
                pieces.append(token)
                emitted.append(token)
                if on_token is not None:
                    on_token(token)

            answer = "".join(pieces).strip()
            if not answer:
                raise AIError("the model sent back an empty answer. try again?", retryable=True)
            return answer
    except httpx.TimeoutException as exc:
        raise AIError(
            f"the model took longer than {config.timeout:.0f}s to say anything", retryable=True
        ) from exc
    except httpx.RequestError as exc:
        raise AIError(
            f"couldn't reach {config.base_url} ({exc.__class__.__name__})", retryable=True
        ) from exc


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


def _http_error(status: int, body: str) -> AIError:
    detail = _detail(body)
    if status == 401:
        return AIError("the api key got rejected (401). is it still valid?")
    if status == 402:
        return AIError("this key is out of credits. even free models need a working key")
    if status == 403:
        return AIError(f"the provider said no (403){detail}")
    if status == 404:
        return AIError(
            f"that model doesn't exist (404){detail}. free models come and go, "
            "point YIKES_MODEL at one that's still around"
        )
    if status == 429:
        return AIError(
            "rate limited. free models get busy, give it a minute or pick another :free one",
            retryable=True,
        )
    if status >= 500:
        return AIError(f"the provider had a moment ({status}){detail}", retryable=True)
    return AIError(f"the request failed ({status}){detail}")


def _detail(body: str) -> str:
    try:
        payload = json.loads(body)
    except json.JSONDecodeError:
        return ""
    error = payload.get("error")
    message = error.get("message") if isinstance(error, dict) else payload.get("message")
    if not message:
        return ""
    return f": {str(message)[:200]}"


def _float_env(name: str, default: float) -> float:
    try:
        return float(os.environ.get(name, default))
    except ValueError:
        return default
