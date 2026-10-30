"""Dig the source files out of an error message.

The model can't see your disk, and half of a useful answer is just
knowing what was on the line that blew up. So we look for file paths
in the output and paste the interesting bits along with the error.
"""
from __future__ import annotations

import re
from pathlib import Path

MAX_FILES = 4
SNIPPET_RADIUS = 6
MAX_CHARS = 7000
MAX_FILE_BYTES = 500_000

# python tracebacks
_TRACEBACK = re.compile(r'File "([^"]+)", line (\d+)')
# everything else that looks like path/to/thing.py:12 or path.js:12:5
_LOCATION = re.compile(r"([\w./\\:-]*[\w-]+\.[A-Za-z0-9]{1,5}):(\d+)(?::\d+)?")

_SKIP_PARTS = {
    ".git",
    ".venv",
    "venv",
    "node_modules",
    "site-packages",
    "__pycache__",
    ".pytest_cache",
}


def find_refs(text: str, cwd: Path) -> list[tuple[Path, int]]:
    """Return (file, line) pairs mentioned in the output, in order, deduped."""
    refs: list[tuple[Path, int]] = []
    seen: set[tuple[Path, int]] = set()

    for pattern in (_TRACEBACK, _LOCATION):
        for raw_path, raw_line in pattern.findall(text):
            path = _resolve(raw_path, cwd)
            if path is None:
                continue
            try:
                line = int(raw_line)
            except ValueError:
                continue
            key = (path, line)
            if key in seen:
                continue
            seen.add(key)
            refs.append(key)
            if len(refs) >= MAX_FILES * 3:
                return refs
    return refs


def build_context(text: str, cwd: Path) -> str:
    """Turn the refs into a few source snippets we can hand to the model."""
    blocks: list[str] = []
    used = 0
    seen: set[Path] = set()

    for path, line in find_refs(text, cwd):
        if path in seen:
            continue
        block = snippet(path, line, label=_label(path, cwd))
        if not block:
            continue
        if used + len(block) > MAX_CHARS:
            break
        seen.add(path)
        blocks.append(block)
        used += len(block)

    return "\n\n".join(blocks)


def snippet(path: Path, line: int, radius: int = SNIPPET_RADIUS, label: str | None = None) -> str:
    try:
        if path.stat().st_size > MAX_FILE_BYTES:
            return ""
        text = path.read_text("utf-8", errors="replace")
    except OSError:
        return ""

    lines = text.splitlines()
    if not lines:
        return ""

    target = max(1, min(line, len(lines)))
    start = max(1, target - radius)
    end = min(len(lines), target + radius)
    width = len(str(end))

    out = [f"{label or path.name} (line {target})"]
    for number in range(start, end + 1):
        marker = ">" if number == target else " "
        out.append(f"{marker} {number:>{width}} | {lines[number - 1]}")
    return "\n".join(out)


def _resolve(raw: str, cwd: Path) -> Path | None:
    raw = raw.strip().strip("'\"")
    if not raw or raw.startswith("<"):
        return None

    path = Path(raw)
    if not path.is_absolute():
        path = cwd / path
    try:
        path = path.resolve()
    except OSError:
        return None

    if not path.is_file():
        return None
    if any(part in _SKIP_PARTS for part in path.parts):
        return None
    return path


def _label(path: Path, cwd: Path) -> str:
    try:
        return path.relative_to(cwd.resolve()).as_posix()
    except ValueError:
        return str(path)
