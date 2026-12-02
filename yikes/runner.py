"""Run a command and keep whatever it spat out."""
from __future__ import annotations

import os
import subprocess
import time
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

DEFAULT_TIMEOUT = 120.0


class CommandNotFound(RuntimeError):
    """The command doesn't exist, or at least not anywhere we can see."""


@dataclass
class Result:
    command: list[str]
    exit_code: int
    stdout: str
    stderr: str
    duration: float
    timed_out: bool = False

    @property
    def ok(self) -> bool:
        return self.exit_code == 0 and not self.timed_out

    @property
    def output(self) -> str:
        # stderr first, that's where the interesting part usually is
        chunks = [part.strip() for part in (self.stderr, self.stdout) if part.strip()]
        return "\n".join(chunks)


def run(
    command: Sequence[str],
    *,
    timeout: float = DEFAULT_TIMEOUT,
    cwd: str | os.PathLike[str] | None = None,
    env: Mapping[str, str] | None = None,
) -> Result:
    argv = list(command)
    started = time.perf_counter()
    merged_env = {**os.environ, **(env or {})}

    try:
        proc = subprocess.run(
            argv,
            cwd=cwd,
            env=merged_env,
            capture_output=True,
            text=True,
            errors="replace",
            timeout=timeout,
            check=False,
            creationflags=_creation_flags(),
        )
    except FileNotFoundError as exc:
        raise CommandNotFound(argv[0]) from exc
    except subprocess.TimeoutExpired as exc:
        return Result(
            command=argv,
            exit_code=124,
            stdout=_as_text(exc.stdout),
            stderr=_as_text(exc.stderr),
            duration=time.perf_counter() - started,
            timed_out=True,
        )

    return Result(
        command=argv,
        exit_code=proc.returncode,
        stdout=proc.stdout or "",
        stderr=proc.stderr or "",
        duration=time.perf_counter() - started,
    )


def _as_text(value: str | bytes | None) -> str:
    if value is None:
        return ""
    if isinstance(value, bytes):
        return value.decode("utf-8", "replace")
    return value


def _creation_flags() -> int:
    # keeps console windows from flashing when the frozen gui runs stuff
    if os.name != "nt":
        return 0
    return getattr(subprocess, "CREATE_NO_WINDOW", 0)
