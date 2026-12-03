import json

from yikes import gui_support


def test_settings_roundtrip(monkeypatch, tmp_path):
    target = tmp_path / "cfg" / "config.json"
    monkeypatch.setattr(gui_support, "config_path", lambda: target)

    assert gui_support.load_settings() == {}

    gui_support.save_settings({"api_key": "k", "model": "free/thing"})

    assert json.loads(target.read_text(encoding="utf-8")) == {
        "api_key": "k",
        "model": "free/thing",
    }
    assert gui_support.load_settings() == {"api_key": "k", "model": "free/thing"}


def test_broken_config_doesnt_explode(monkeypatch, tmp_path):
    target = tmp_path / "config.json"
    target.write_text("{not json", encoding="utf-8")
    monkeypatch.setattr(gui_support, "config_path", lambda: target)
    assert gui_support.load_settings() == {}


def test_no_key_means_no_config(monkeypatch):
    monkeypatch.delenv("YIKES_API_KEY", raising=False)
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    assert gui_support.config_from_settings({}) is None


def test_saved_settings_beat_the_environment(monkeypatch):
    for name in ("YIKES_API_KEY", "OPENROUTER_API_KEY", "YIKES_MODEL"):
        monkeypatch.delenv(name, raising=False)

    config = gui_support.config_from_settings({"api_key": "abc", "model": "free/thing"})

    assert config is not None
    assert config.api_key == "abc"
    assert config.model == "free/thing"


def test_split_command_keeps_windows_paths_intact():
    assert gui_support.split_command("pytest -q") == ["pytest", "-q"]
    assert gui_support.split_command('python "my script.py"') == ["python", "my script.py"]
    assert gui_support.split_command(r"python C:\dev\app.py") == ["python", r"C:\dev\app.py"]


def test_find_python_finds_something():
    assert gui_support.find_python()
