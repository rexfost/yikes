"""The bit you actually type at."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from rich.console import Console
from rich.markdown import Markdown
from rich.markup import escape
from rich.panel import Panel
from rich.text import Text

from . import __version__, ai, context, prompt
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
        "-e",
        "--explain",
        metavar="FILE",
        help="don't run anything, just explain an error log ('-' reads stdin)",
    )
    parser.add_argument("--no-ai", action="store_true", help="just run the command, ask nobody")
    parser.add_argument("--model", metavar="MODEL", help="override YIKES_MODEL for this run")
    parser.add_argument(
        "--timeout",
        type=float,
        default=120.0,
        metavar="SECONDS",
        help="kill the command after this long (default: 120)",
    )
    parser.add_argument("--json", action="store_true", help="machine readable output")
    parser.add_argument("-q", "--quiet", action="store_true", help="hide the command's output")
    parser.add_argument("--gui", action="store_true", help="open the little window instead")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")

    args = parser.parse_args(argv)

    if args.command and args.command[0] == "--":
        args.command = args.command[1:]
    if not args.command and not args.explain and not args.gui:
        parser.error("give me something to run, like: yikes -- pytest -q")
    if args.command and args.explain:
        parser.error("either run something or explain a log, not both")
    if args.gui and (args.command or args.explain):
        parser.error("--gui doesn't take a command")
    return args


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.gui:
        from .gui import main as gui_main

        gui_main()
        return 0
    if args.explain:
        return explain(args)
    if args.json:
        return run_json(args)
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

    if args.no_ai:
        return result.exit_code

    return _diagnose(result, args)


def run_json(args: argparse.Namespace) -> int:
    try:
        result = run(args.command, timeout=args.timeout)
    except CommandNotFound as exc:
        print(json.dumps({"ok": False, "error": f"command not found: {exc.args[0]}"}))
        return 127

    out: dict[str, object] = {
        "ok": result.ok,
        "exit_code": result.exit_code,
        "timed_out": result.timed_out,
        "duration": round(result.duration, 3),
        "stdout": result.stdout,
        "stderr": result.stderr,
    }

    if not result.ok and not args.no_ai:
        config = ai.Config.from_env(model=args.model)
        if config is None:
            out["ai_error"] = "no api key set"
        else:
            try:
                files = context.build_context(result.output, Path.cwd())
                out["diagnosis"] = ai.ask(config, prompt.build_messages(result, files))
            except ai.AIError as exc:
                out["ai_error"] = str(exc)

    print(json.dumps(out, indent=2))
    return result.exit_code


def explain(args: argparse.Namespace) -> int:
    if args.explain == "-":
        log = sys.stdin.read()
    else:
        try:
            log = Path(args.explain).read_text("utf-8", errors="replace")
        except OSError as exc:
            err_console.print(f"[red]can't read that:[/red] {escape(str(exc))}")
            return 1

    if not log.strip():
        err_console.print("[red]that log is empty[/red]")
        return 1

    config = ai.Config.from_env(model=args.model)
    if config is None:
        _show_missing_key()
        return 2

    if args.json:
        try:
            answer = ai.ask(config, prompt.build_log_messages(log))
        except ai.AIError as exc:
            print(json.dumps({"error": str(exc)}))
            return 1
        print(json.dumps({"diagnosis": answer}, indent=2))
        return 0

    messages = prompt.build_log_messages(log)
    files = context.build_context(log, Path.cwd())
    if files:
        messages[-1]["content"] += f"\n\nbits of the files it mentions:\n```\n{files}\n```"

    answer = _ask(config, messages)
    if answer is None:
        return 1

    _print_answer(answer)
    return 0


def _diagnose(result: Result, args: argparse.Namespace) -> int:
    config = ai.Config.from_env(model=args.model)
    if config is None:
        _show_missing_key()
        return result.exit_code

    files = context.build_context(result.output, Path.cwd())
    answer = _ask(config, prompt.build_messages(result, files))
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


def _show_missing_key() -> None:
    console.print()
    console.print("[yellow]no api key, so i can't ask anyone.[/yellow]")
    console.print("grab a free one at [link=https://openrouter.ai/keys]openrouter.ai/keys[/link], then:")
    console.print("  [bold]export YIKES_API_KEY=sk-or-...[/bold]")
    console.print('  [dim]windows:[/dim] [bold]setx YIKES_API_KEY "sk-or-..."[/bold]')
    console.print("[dim]or pass --no-ai if you just wanted the error.[/dim]")
