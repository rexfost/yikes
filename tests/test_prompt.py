from yikes import prompt
from yikes.runner import Result


def test_truncate_keeps_both_ends():
    text = "a" * 5000 + "TAIL"
    out = prompt.truncate(text, limit=1000, head=400)

    assert out.startswith("a" * 400)
    assert out.endswith("TAIL")
    assert "characters snipped" in out
    assert len(out) < len(text)


def test_messages_have_the_command_the_output_and_the_file():
    result = Result(
        command=["python", "foo.py"],
        exit_code=1,
        stdout="",
        stderr="boom",
        duration=0.5,
    )

    messages = prompt.build_messages(result, files="foo.py (line 2)\n> 2 | 1 / 0")

    assert messages[0]["role"] == "system"
    assert "python foo.py" in messages[1]["content"]
    assert "exit 1" in messages[1]["content"]
    assert "boom" in messages[1]["content"]
    assert "1 / 0" in messages[1]["content"]


def test_quotes_arguments_with_spaces():
    assert prompt.pretty_command(["python", "my script.py"]) == 'python "my script.py"'
