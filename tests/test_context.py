from yikes import context


def test_finds_the_line_from_a_python_traceback(tmp_path):
    source = tmp_path / "broken.py"
    source.write_text("x = 1\ny = 2\nz = x / 0\n", encoding="utf-8")

    traceback = (
        "Traceback (most recent call last):\n"
        f'  File "{source}", line 3, in <module>\n'
        "ZeroDivisionError: division by zero\n"
    )

    found = context.build_context(traceback, tmp_path)

    assert "broken.py" in found
    assert "z = x / 0" in found
    assert "> 3 |" in found


def test_skips_files_that_arent_there(tmp_path):
    traceback = 'File "nope.py", line 3, in <module>'
    assert context.build_context(traceback, tmp_path) == ""


def test_does_not_paste_half_the_disk(tmp_path):
    source = tmp_path / "big.py"
    source.write_text("\n".join(f"line {i}" for i in range(1000)), encoding="utf-8")

    found = context.build_context(f'File "{source}", line 500', tmp_path)

    assert "line 500" in found
    assert "line 1\n" not in found
