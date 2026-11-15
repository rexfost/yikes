import json

from yikes import cli
from yikes.runner import Result


def make_result(**overrides):
    values = {
        "command": ["pytest"],
        "exit_code": 1,
        "stdout": "",
        "stderr": "boom",
        "duration": 0.01,
    }
    values.update(overrides)
    return Result(**values)


def test_hands_back_the_commands_exit_code(monkeypatch):
    monkeypatch.setattr(cli, "run", lambda *a, **k: make_result(exit_code=9))
    assert cli.main(["--no-ai", "--", "pytest"]) == 9


def test_json_mode_is_actually_json(monkeypatch, capsys):
    monkeypatch.setattr(cli, "run", lambda *a, **k: make_result(exit_code=2, stderr="nope"))

    code = cli.main(["--json", "--no-ai", "--", "pytest"])
    payload = json.loads(capsys.readouterr().out)

    assert code == 2
    assert payload["exit_code"] == 2
    assert payload["stderr"] == "nope"


def test_asks_the_model_when_it_fails(monkeypatch, capsys):
    monkeypatch.setattr(cli, "run", lambda *a, **k: make_result())
    monkeypatch.setenv("YIKES_API_KEY", "test-key")

    def fake_ask(config, messages):
        return "you divided by zero"

    monkeypatch.setattr(cli.ai, "ask", fake_ask)

    code = cli.main(["--", "pytest"])

    assert code == 1
    assert "you divided by zero" in capsys.readouterr().out
