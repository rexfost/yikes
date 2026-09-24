"""Turn a failed run into something worth sending to a model."""
from __future__ import annotations

from .runner import Result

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


def build_messages(result: Result) -> list[dict[str, str]]:
    """Messages for a failed command."""
    parts = [
        f"command: {pretty_command(result.command)}",
        f"result: exit {result.exit_code}",
        "",
        "output:",
        "```",
        result.output or "(no output, it just died)",
        "```",
    ]

    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": "\n".join(parts)},
    ]


def _quote(part: str) -> str:
    if not part or any(char.isspace() for char in part):
        return f'"{part}"'
    return part
