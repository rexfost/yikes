"""Bits the gui needs that don't need a window.

Kept separate so the tests can poke at them without a display.
"""
from __future__ import annotations

import json
import os
import shlex
import shutil
import sys
from pathlib import Path

from . import ai


def config_path() -> Path:
    if os.name == "nt":
        base = Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming")
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    return base / "yikes" / "config.json"


def load_settings() -> dict[str, str]:
    try:
        raw = json.loads(config_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(raw, dict):
        return {}
    return {str(key): str(value) for key, value in raw.items()}


def save_settings(settings: dict[str, str]) -> Path:
    path = config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(settings, indent=2) + "\n", encoding="utf-8")
    if os.name != "nt":
        try:
            path.chmod(0o600)
        except OSError:
            pass
    return path


def config_from_settings(settings: dict[str, str]) -> ai.Config | None:
    """Same rules as the cli, except the gui can also save the key for you."""
    key = (
        settings.get("api_key")
        or os.environ.get("YIKES_API_KEY")
        or os.environ.get("OPENROUTER_API_KEY")
    )
    if not key:
        return None

    try:
        timeout = float(settings.get("timeout") or os.environ.get("YIKES_TIMEOUT") or 90)
    except ValueError:
        timeout = 90.0

    return ai.Config(
        api_key=key,
        model=settings.get("model") or os.environ.get("YIKES_MODEL") or ai.DEFAULT_MODEL,
        base_url=(
            settings.get("base_url") or os.environ.get("YIKES_BASE_URL") or ai.DEFAULT_BASE_URL
        ).rstrip("/"),
        timeout=timeout,
    )


def find_python(settings: dict[str, str] | None = None) -> str | None:
    """The interpreter we should use. Frozen exes can't be their own python."""
    if not getattr(sys, "frozen", False):
        return sys.executable

    custom = (settings or {}).get("python_path")
    if custom and Path(custom).is_file():
        return custom

    for name in ("python", "python3", "py"):
        found = shutil.which(name)
        if found:
            return found
    return None


def split_command(text: str) -> list[str]:
    """Split something typed in a text box without mangling windows paths."""
    try:
        parts = shlex.split(text, posix=False)
    except ValueError:
        parts = text.split()

    cleaned: list[str] = []
    for part in parts:
        if len(part) >= 2 and part[0] == part[-1] and part[0] in "\"'":
            part = part[1:-1]
        cleaned.append(part)
    return cleaned
