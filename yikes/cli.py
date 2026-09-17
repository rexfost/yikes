"""The bit you actually type at."""
from __future__ import annotations

import argparse

from .runner import run


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="yikes", description="run something, see what happens")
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
    return result.exit_code
