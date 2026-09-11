"""Run a command and keep whatever it spat out."""
from __future__ import annotations

import subprocess
from dataclasses import dataclass


@dataclass
class Result:
    command: list[str]
    exit_code: int
    stdout: str
    stderr: str

    @property
    def ok(self) -> bool:
        return self.exit_code == 0

    @property
    def output(self) -> str:
        # stderr first, that's where the interesting part usually is
        chunks = [part.strip() for part in (self.stderr, self.stdout) if part.strip()]
        return "\n".join(chunks)


def run(command: list[str]) -> Result:
    proc = subprocess.run(command, capture_output=True, text=True, check=False)
    return Result(
        command=command,
        exit_code=proc.returncode,
        stdout=proc.stdout,
        stderr=proc.stderr,
    )
