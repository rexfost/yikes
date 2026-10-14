"""The bit you actually type at."""
from __future__ import annotations

import argparse

from rich.console import Console
from rich.markdown import Markdown
from rich.markup import escape
from rich.panel import Panel
from rich.text import Text

from . import __version__, ai, prompt
from .runner import CommandNotFound, Result, run

console = Console()
err_console = Console(stderr=True)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="yikes",
        description="run something. if it breaks, ask a free model why.",
        epilog="example: yikes -- pytest -q",
    )
    parser.add_argument(
        "command",
        nargs=argparse.REMAINDER,
        help="the command to run, after a --",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=120.0,
        metavar="SECONDS",
        help="kill the command after this long (default: 120)",
    )
    parser.add_argument("-q", "--quiet", action="store_true", help="hide the command's output")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")

    args = parser.parse_args(argv)

    if args.command and args.command[0] == "--":
        args.command = args.command[1:]
    if not args.command:
        parser.error("give me something to run, like: yikes -- pytest -q")
    return args


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    return run_human(args)


def run_human(args: argparse.Namespace) -> int:
    console.print(Text("$ " + prompt.pretty_command(args.command), style="dim"))

    try:
        result = run(args.command, timeout=args.timeout)
    except CommandNotFound as exc:
        err_console.print(f"[red]can't find[/red] [bold]{escape(exc.args[0])}[/bold]")
        err_console.print("[dim]is it installed, and on your PATH?[/dim]")
        return 127
    except KeyboardInterrupt:
        err_console.print("\n[dim]stopped.[/dim]")
        return 130

    if not args.quiet and result.output:
        _print_output(result.output)

    if result.ok:
        console.print(f"[green]ok[/green] exit 0 [dim]({result.duration:.2f}s)[/dim]")
        return 0

    if result.timed_out:
        console.print(f"[red]x[/red] gave up after {args.timeout:.0f}s [dim](exit {result.exit_code})[/dim]")
    else:
        console.print(f"[red]x[/red] exit {result.exit_code} [dim]({result.duration:.2f}s)[/dim]")

    return _diagnose(result, args)


def _diagnose(result: Result, args: argparse.Namespace) -> int:
    try:
        config = ai.Config.from_env()
    except ai.AIError as exc:
        err_console.print(f"[yellow]can't ask anyone:[/yellow] {escape(str(exc))}")
        return result.exit_code

    answer = _ask(config, prompt.build_messages(result))
    if answer is not None:
        _print_answer(answer)
    return result.exit_code


def _ask(config: ai.Config, messages: list[dict[str, str]]) -> str | None:
    # we stream so the slow free models don't time out, but only show
    # the finished thing. half rendered markdown is worse than a spinner.
    with console.status(f"asking {config.model} ...", spinner="dots"):
        try:
            return ai.ask(config, messages)
        except ai.AIError as exc:
            err_console.print(f"\n[yellow]couldn't get an answer:[/yellow] {escape(str(exc))}")
            return None


def _print_answer(answer: str) -> None:
    console.print()
    console.print(
        Panel(
            Markdown(answer),
            title="[bold]probably this[/bold]",
            border_style="red",
            padding=(0, 1),
        )
    )


def _print_output(output: str, max_lines: int = 80) -> None:
    lines = output.rstrip().splitlines()
    if len(lines) > max_lines:
        console.print(Text(f"... {len(lines) - max_lines} lines above ...", style="dim"))
        lines = lines[-max_lines:]
    console.print(Text("\n".join(lines)), soft_wrap=True)
    console.print()
