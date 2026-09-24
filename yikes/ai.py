"""Talking to a free model. No dependencies, just urllib doing its thing."""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request

DEFAULT_BASE_URL = "https://openrouter.ai/api/v1"
DEFAULT_MODEL = "qwen/qwen-2.5-coder-32b-instruct:free"


class AIError(RuntimeError):
    """Something went wrong on the way to the model."""


def ask(messages: list[dict[str, str]]) -> str:
    key = os.environ.get("YIKES_API_KEY") or os.environ.get("OPENROUTER_API_KEY")
    if not key:
        raise AIError("no api key set. i need YIKES_API_KEY")

    payload = {
        "model": os.environ.get("YIKES_MODEL") or DEFAULT_MODEL,
        "messages": messages,
    }
    request = urllib.request.Request(
        f"{DEFAULT_BASE_URL}/chat/completions",
        data=json.dumps(payload).encode(),
        headers={
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
        },
    )

    try:
        with urllib.request.urlopen(request, timeout=90) as response:
            body = json.load(response)
    except urllib.error.HTTPError as exc:
        raise AIError(f"the request failed ({exc.code})") from exc
    except urllib.error.URLError as exc:
        raise AIError(f"couldn't reach openrouter ({exc.reason})") from exc

    choices = body.get("choices") or []
    if not choices:
        raise AIError("the model sent back nothing")
    return choices[0]["message"]["content"].strip()
