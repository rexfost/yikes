"""The bit you actually type at."""
from __future__ import annotations

import argparse

from . import ai, prompt
from .runner import run


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="yikes",
        description="run something, and if it dies ask a free model why",
    )
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args(argv)

    command = args.command
    if command and command[0] == "--":
        command = command[1:]
    if not command:
        parser.error("what am i supposed to run? try: yikes -- pytest")

    result = run(command)
    if result.output:
        print(result.output)

    if result.ok:
        print("ok")
        return 0

    print(f"exit {result.exit_code}")
    print()
    print("asking the model, one sec...")
    try:
        config = ai.Config.from_env()
        ai.ask(
            config,
            prompt.build_messages(result),
            on_token=lambda token: print(token, end="", flush=True),
        )
    except ai.AIError as exc:
        print(f"\ncouldn't ask: {exc}")
        return result.exit_code

    print()
    return result.exit_code
