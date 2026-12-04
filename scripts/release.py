"""Bump the version, tag it and push. the build workflow does the rest."""

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def replace_once(path: Path, pattern: str, replacement: str) -> None:
    text = path.read_text(encoding="utf-8")
    updated, count = re.subn(pattern, replacement, text, count=1, flags=re.MULTILINE)
    if count != 1:
        raise SystemExit(f"couldn't find the version in {path}")
    path.write_text(updated, encoding="utf-8")


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: python scripts/release.py 0.4.1")
        return 1

    version = sys.argv[1].lstrip("v")
    if not re.fullmatch(r"\d+\.\d+\.\d+", version):
        print("that doesn't look like a version (try 0.4.1)")
        return 1

    replace_once(ROOT / "pyproject.toml", r'^version = "[^"]+"', f'version = "{version}"')
    replace_once(ROOT / "yikes" / "__init__.py", r'^__version__ = "[^"]+"', f'__version__ = "{version}"')

    subprocess.run(["git", "add", "pyproject.toml", "yikes/__init__.py"], cwd=ROOT, check=True)
    subprocess.run(["git", "commit", "-m", f"bump to {version}"], cwd=ROOT, check=True)
    subprocess.run(["git", "tag", "-a", f"v{version}", "-m", f"v{version}"], cwd=ROOT, check=True)
    subprocess.run(["git", "push", "--follow-tags"], cwd=ROOT, check=True)
    print(f"pushed v{version}, the exe will show up on the releases page in a couple of minutes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
