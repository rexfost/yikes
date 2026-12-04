"""Point pyinstaller at this, not at yikes/gui.py (relative imports)."""
import sys


def main() -> int:
    if "--version" in sys.argv:
        from yikes import __version__

        print(__version__)
        return 0

    from yikes.gui import main as gui_main

    gui_main()
    return 0


if __name__ == "__main__":
    sys.exit(main())
