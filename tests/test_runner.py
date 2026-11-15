import sys

import pytest

from yikes.runner import CommandNotFound, run


def test_successful_run():
    result = run([sys.executable, "-c", "print('hi')"])
    assert result.ok
    assert result.exit_code == 0
    assert "hi" in result.stdout


def test_failure_keeps_stderr_and_code():
    result = run([sys.executable, "-c", "import sys; sys.stderr.write('boom'); sys.exit(3)"])
    assert not result.ok
    assert result.exit_code == 3
    assert "boom" in result.stderr
    assert "boom" in result.output


def test_timeout_doesnt_hang_forever():
    result = run([sys.executable, "-c", "import time; time.sleep(5)"], timeout=0.5)
    assert result.timed_out
    assert not result.ok
    assert result.exit_code == 124


def test_missing_command():
    with pytest.raises(CommandNotFound):
        run(["yikes-definitely-not-a-real-binary"])
