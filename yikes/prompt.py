"""Turn a failed run into something worth sending to a model."""
from __future__ import annotations

from .runner import Result

MAX_OUTPUT_CHARS = 9000
KEEP_HEAD = 2500

SYSTEM_PROMPT = """\
You're a developer helping a friend figure out why their code broke. You know your stuff and you don't make a big deal out of it.

How to answer:
- Lead with what actually went wrong, in a sentence or two. Don't restate the error back at them, they can read.
- Then say how to fix it. Be concrete. If it's a one line fix, show the line.
- Short code blocks are fine. Don't rewrite their whole file.
- Sound like a person, not a support article. Contractions, lowercase, a little bluntness are all fine. Never mention being an AI.
- If the output is too vague to be sure, say what you'd check next instead of guessing with confidence.
- Don't pad. Three lines is a good answer when the bug is small.
"""


def pretty_command(command: list[str]) -> str:
    return " ".join(_quote(part) for part in command)


def build_messages(result: Result, files: str = "") -> list[dict[str, str]]:
    """Messages for a failed command."""
    status = f"exit {result.exit_code}"
    if result.timed_out:
        status += " (killed it, it was taking forever)"

    parts = [
        f"command: {pretty_command(result.command)}",
        f"result: {status}",
        f"took: {result.duration:.2f}s",
        "",
        "output:",
        "```",
        truncate(result.output) or "(no output, it just died)",
        "```",
    ]

    if files:
        parts += [
            "",
            "bits of the files it mentions (the line starting with > is where it blew up):",
            "```",
            files,
            "```",
        ]

    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": "\n".join(parts)},
    ]


def build_log_messages(log: str) -> list[dict[str, str]]:
    """Messages for a log someone pasted in with --explain."""
    body = truncate(log.strip()) or "(empty)"
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {
            "role": "user",
            "content": f"someone pasted this error and wants to know what went wrong:\n\n```\n{body}\n```",
        },
    ]


def truncate(text: str, limit: int = MAX_OUTPUT_CHARS, head: int = KEEP_HEAD) -> str:
    """Keep the start and the end. The end is usually the actual traceback."""
    if len(text) <= limit:
        return text
    tail = limit - head
    return (
        f"{text[:head]}\n\n"
        f"[... {len(text) - limit} characters snipped ...]\n\n"
        f"{text[-tail:]}"
    )


def _quote(part: str) -> str:
    if not part or any(char.isspace() for char in part):
        return f'"{part}"'
    return part
