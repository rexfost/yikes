"""The bit you actually type at."""
from __future__ import annotations

import argparse

from . import ai, prompt
from .runner import CommandNotFound, run


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="yikes",
        description="run something, and if it dies ask a free model why",
    )
    parser.add_argument("command", nargs=argparse.REMAINDER)
    parser.add_argument(
        "--timeout",
        type=float,
        default=120.0,
        metavar="SECONDS",
        help="kill the command after this long (default: 120)",
    )
    args = parser.parse_args(argv)

    command = args.command
    if command and command[0] == "--":
        command = command[1:]
    if not command:
        parser.error("what am i supposed to run? try: yikes -- pytest")

    try:
        result = run(command, timeout=args.timeout)
    except CommandNotFound as exc:
        print(f"can't find {exc.args[0]}. is it installed, and on your PATH?")
        return 127

    if result.output:
        print(result.output)

    if result.ok:
        print(f"ok ({result.duration:.2f}s)")
        return 0

    if result.timed_out:
        print(f"gave up after {args.timeout:.0f}s")
    else:
        print(f"exit {result.exit_code} ({result.duration:.2f}s)")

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
