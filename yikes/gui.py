"""A little window, for when typing commands feels like too much."""
from __future__ import annotations

import ctypes
import os
import queue
import shutil
import tempfile
import threading
import tkinter as tk
import webbrowser
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from tkinter.scrolledtext import ScrolledText

from . import __version__, ai, context, prompt
from .gui_support import (
    config_from_settings,
    config_path,
    find_python,
    load_settings,
    save_settings,
    split_command,
)
from .runner import CommandNotFound, run

MONO = ("Consolas", 10)
GOOD = "#2e7d32"
BAD = "#c62828"
WARN = "#a15c00"
DIM = "#777777"


class YikesApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title(f"yikes {__version__}")
        self.geometry("1040x780")
        self.minsize(800, 620)

        self.settings = load_settings()
        self.results: queue.Queue[tuple[str, object]] = queue.Queue()
        self.busy = False
        self.expect_answer = False
        self.code_path: Path | None = None
        self.temp_dir: Path | None = None

        self.model_var = tk.StringVar(value=self.settings.get("model") or ai.DEFAULT_MODEL)
        self.key_var = tk.StringVar(value=self.settings.get("api_key", ""))
        self.command_var = tk.StringVar()
        self.timeout_var = tk.StringVar(value="120")
        self.no_ai_var = tk.BooleanVar(value=False)
        self.status_var = tk.StringVar(value="ready")

        self._build()
        self.after(80, self._drain)

    # ---------------------------------------------------------------- layout

    def _build(self) -> None:
        root = ttk.Frame(self, padding=12)
        root.pack(fill="both", expand=True)

        header = ttk.Frame(root)
        header.pack(fill="x")
        ttk.Label(header, text="yikes", font=("Segoe UI", 18, "bold")).pack(side="left")
        ttk.Label(
            header, text="run something, find out why it broke", foreground=DIM
        ).pack(side="left", padx=10)
        python = find_python(self.settings)
        ttk.Label(
            header,
            text=f"python: {Path(python).name if python else 'not found'}",
            foreground=DIM,
        ).pack(side="right")

        notebook = ttk.Notebook(root)
        notebook.pack(fill="x", pady=(10, 8))
        self.notebook = notebook
        self._build_command_tab(notebook)
        self._build_code_tab(notebook)

        panes = ttk.Panedwindow(root, orient="vertical")
        panes.pack(fill="both", expand=True)
        self.output = self._text_pane(panes, "output")
        self.answer = self._text_pane(panes, "diagnosis")

        self._build_settings_bar(root)
        self.status_label = ttk.Label(root, textvariable=self.status_var, foreground=DIM)
        self.status_label.pack(fill="x", pady=(8, 0))

        self.bind("<F5>", lambda event: self._run_current_tab())

    def _build_command_tab(self, notebook: ttk.Notebook) -> None:
        tab = ttk.Frame(notebook, padding=10)
        notebook.add(tab, text="  run a command  ")

        row = ttk.Frame(tab)
        row.pack(fill="x")
        ttk.Label(row, text="command").pack(side="left")
        entry = ttk.Entry(row, textvariable=self.command_var)
        entry.pack(side="left", fill="x", expand=True, padx=8)
        entry.bind("<Return>", lambda event: self.run_command())
        self.command_button = ttk.Button(row, text="run it", command=self.run_command)
        self.command_button.pack(side="right")

        hints = ttk.Frame(tab)
        hints.pack(fill="x", pady=(8, 0))
        ttk.Label(hints, text="e.g. pytest -q, python app.py, npm test", foreground=DIM).pack(
            side="left"
        )
        ttk.Label(hints, text="timeout").pack(side="right", padx=(0, 4))
        ttk.Spinbox(
            hints, from_=1, to=3600, width=6, textvariable=self.timeout_var
        ).pack(side="right", padx=(0, 12))
        ttk.Checkbutton(
            hints, text="just run it, don't ask the ai", variable=self.no_ai_var
        ).pack(side="right", padx=(0, 16))

    def _build_code_tab(self, notebook: ttk.Notebook) -> None:
        tab = ttk.Frame(notebook, padding=10)
        notebook.add(tab, text="  write code  ")

        bar = ttk.Frame(tab)
        bar.pack(fill="x", pady=(0, 6))
        ttk.Button(bar, text="open .py", command=self.open_file).pack(side="left")
        ttk.Button(bar, text="save as", command=self.save_file).pack(side="left", padx=6)

        self.code_button = ttk.Button(bar, text="run this", command=self.run_code)
        self.code_button.pack(side="right")
        self.ask_button = ttk.Button(bar, text="ask the ai", command=self.ask_about_code)
        self.ask_button.pack(side="right", padx=6)

        self.editor = ScrolledText(tab, height=14, undo=True, wrap="word", font=MONO)
        self.editor.pack(fill="both", expand=True)
        self.editor.insert("1.0", "# paste something here, or open a file\n")
        ttk.Label(
            tab,
            text="running this needs a python on your machine. the exe can't be one.",
            foreground=DIM,
        ).pack(anchor="w", pady=(6, 0))

    def _build_settings_bar(self, root: ttk.Frame) -> None:
        bar = ttk.Frame(root)
        bar.pack(fill="x", pady=(8, 0))

        ttk.Label(bar, text="model").pack(side="left")
        ttk.Entry(bar, textvariable=self.model_var, width=34).pack(side="left", padx=(6, 14))

        ttk.Label(bar, text="api key").pack(side="left")
        ttk.Entry(bar, textvariable=self.key_var, show="*", width=40).pack(
            side="left", padx=(6, 10)
        )
        ttk.Button(bar, text="save", command=self.save_key).pack(side="left")

        link = ttk.Label(bar, text="get a free key", foreground="#1a73e8", cursor="hand2")
        link.pack(side="left", padx=14)
        link.bind("<Button-1>", lambda event: webbrowser.open("https://openrouter.ai/keys"))

    def _text_pane(self, parent: ttk.Panedwindow, title: str) -> ScrolledText:
        frame = ttk.Frame(parent, padding=(0, 4))
        ttk.Label(frame, text=title, foreground=DIM).pack(anchor="w")
        widget = ScrolledText(frame, height=8, wrap="word", font=MONO, state="disabled")
        widget.pack(fill="both", expand=True)
        widget.tag_configure("good", foreground=GOOD)
        widget.tag_configure("bad", foreground=BAD)
        widget.tag_configure("dim", foreground=DIM)
        parent.add(frame, weight=1)
        return widget

    # ---------------------------------------------------------------- actions

    def _run_current_tab(self) -> None:
        if self.notebook.index("current") == 0:
            self.run_command()
        else:
            self.run_code()

    def run_command(self) -> None:
        text = self.command_var.get().strip()
        if not text:
            self._status("nothing to run", BAD)
            return
        command = split_command(text)
        if not command:
            return
        self._start(command=command, cwd=Path.cwd())

    def run_code(self) -> None:
        code = self._editor_text()
        if not code.strip():
            self._status("the editor is empty", BAD)
            return

        python = find_python(self.settings)
        if python is None:
            messagebox.showerror(
                "no python",
                "the exe can't run python by itself.\n\n"
                "install python from python.org, then try again. "
                "you can also drop the interpreter path into the config file "
                f"at {config_path()}.",
            )
            self._status("no python interpreter found", BAD)
            return

        path = self._save_buffer(code)
        self._start(command=[python, str(path)], cwd=path.parent)

    def ask_about_code(self) -> None:
        code = self._editor_text()
        if not code.strip():
            self._status("the editor is empty", BAD)
            return

        messages = [
            {"role": "system", "content": prompt.SYSTEM_PROMPT},
            {
                "role": "user",
                "content": (
                    "here's some code i'm sitting on. nothing crashed yet, "
                    "tell me if anything looks off and what you'd change:\n\n"
                    f"```python\n{code[:8000]}\n```"
                ),
            },
        ]
        self._start(messages=messages, banner="asking about the editor ...")

    def open_file(self) -> None:
        name = filedialog.askopenfilename(
            filetypes=[("python", "*.py"), ("all files", "*.*")]
        )
        if not name:
            return
        path = Path(name)
        try:
            text = path.read_text("utf-8", errors="replace")
        except OSError as exc:
            messagebox.showerror("couldn't read it", str(exc))
            return
        self.editor.delete("1.0", "end")
        self.editor.insert("1.0", text)
        self.code_path = path
        self._status(f"opened {path.name}")

    def save_file(self) -> None:
        name = filedialog.asksaveasfilename(
            defaultextension=".py", filetypes=[("python", "*.py")]
        )
        if not name:
            return
        path = Path(name)
        path.write_text(self._editor_text(), encoding="utf-8")
        self.code_path = path
        self._status(f"saved {path.name}", GOOD)

    def save_key(self) -> None:
        self.settings.update(self._current_settings())
        path = save_settings(self.settings)
        self._status(f"saved to {path}", GOOD)

    # ---------------------------------------------------------------- running

    def _start(
        self,
        *,
        command: list[str] | None = None,
        cwd: Path | None = None,
        messages: list[dict[str, str]] | None = None,
        banner: str | None = None,
    ) -> None:
        if self.busy:
            return

        config = config_from_settings(self._current_settings())
        ask_ai = not self.no_ai_var.get() or command is None
        timeout = self._timeout()

        self.busy = True
        self.expect_answer = config is not None and (ask_ai or command is None)
        self._set_busy(True)
        self._clear_panes()
        if banner:
            self._write(self.output, banner + "\n\n", "dim")
        self._status("running ...")

        threading.Thread(
            target=self._work,
            args=(command, cwd, config, messages, ask_ai, timeout),
            daemon=True,
        ).start()

    def _work(
        self,
        command: list[str] | None,
        cwd: Path | None,
        config: ai.Config | None,
        messages: list[dict[str, str]] | None,
        ask_ai: bool,
        timeout: float,
    ) -> None:
        if command is not None:
            try:
                result = run(command, cwd=cwd, timeout=timeout)
            except CommandNotFound as exc:
                self.results.put(("missing", exc.args[0]))
                return
            except OSError as exc:
                self.results.put(("crash", str(exc)))
                return

            self.results.put(("result", result))
            if result.ok or not ask_ai:
                return
            if config is None:
                self.results.put(("nokey", None))
                return

            files = context.build_context(result.output, cwd or Path.cwd())
            messages = prompt.build_messages(result, files)

        if config is None:
            self.results.put(("nokey", None))
            return

        try:
            answer = ai.ask(config, messages or [])
        except ai.AIError as exc:
            self.results.put(("ai_error", str(exc)))
            return
        self.results.put(("answer", answer))

    def _drain(self) -> None:
        try:
            while True:
                kind, payload = self.results.get_nowait()
                self._handle(kind, payload)
        except queue.Empty:
            pass
        self.after(80, self._drain)

    def _handle(self, kind: str, payload: object) -> None:
        if kind == "result":
            result = payload
            self._write(self.output, result.output or "(no output)", None)
            if result.timed_out:
                label = "gave up, it was taking forever"
            elif result.ok:
                label = "exit 0"
            else:
                label = f"exit {result.exit_code}"
            tone = "good" if result.ok else "bad"
            self._write(self.output, f"\n\n{label} in {result.duration:.2f}s\n", tone)

            if result.ok or not self.expect_answer:
                self._finish(label, tone)
            else:
                self._status(f"asking {self.model_var.get()} ...")

        elif kind == "answer":
            self._set_text(self.answer, payload)
            self._finish("done", GOOD)

        elif kind == "nokey":
            self._set_text(
                self.answer,
                "no api key yet, so there's nobody to ask.\n\n"
                "get a free one at https://openrouter.ai/keys\n"
                "paste it in the api key box at the bottom and hit save.\n\n"
                'or tick "just run it, don\'t ask the ai" if you only wanted the error.',
            )
            self._finish("no api key", WARN)

        elif kind == "ai_error":
            self._set_text(self.answer, f"couldn't get an answer:\n\n{payload}")
            self._finish("the model let us down", BAD)

        elif kind == "missing":
            self._write(
                self.output,
                f"\n\ncan't find {payload}. is it installed, and on your PATH?",
                "bad",
            )
            self._finish("command not found", BAD)

        elif kind == "crash":
            self._write(self.output, f"\n\nsomething went wrong starting that:\n\n{payload}", "bad")
            self._finish("failed", BAD)

    # ---------------------------------------------------------------- helpers

    def _editor_text(self) -> str:
        return self.editor.get("1.0", "end-1c")

    def _save_buffer(self, code: str) -> Path:
        if self.code_path is not None:
            self.code_path.write_text(code, encoding="utf-8")
            return self.code_path
        self.temp_dir = self.temp_dir or Path(tempfile.mkdtemp(prefix="yikes-"))
        path = self.temp_dir / "snippet.py"
        path.write_text(code, encoding="utf-8")
        return path

    def _current_settings(self) -> dict[str, str]:
        data = dict(self.settings)
        data["model"] = self.model_var.get().strip()
        data["api_key"] = self.key_var.get().strip()
        return data

    def _timeout(self) -> float:
        try:
            value = float(self.timeout_var.get())
        except ValueError:
            value = 120.0
        return max(1.0, value)

    def _settings_location(self) -> str:
        return str(config_path())

    def _set_busy(self, busy: bool) -> None:
        state = ["disabled"] if busy else ["!disabled"]
        for button in (self.command_button, self.code_button, self.ask_button):
            button.state(state)

    def _status(self, text: str, tone: str = DIM) -> None:
        self.status_var.set(text)
        self.status_label.configure(foreground=tone)

    def _write(self, widget: ScrolledText, text: object, tag: str | None) -> None:
        widget.configure(state="normal")
        if tag:
            widget.insert("end", str(text), tag)
        else:
            widget.insert("end", str(text))
        widget.see("end")
        widget.configure(state="disabled")

    @staticmethod
    def _set_text(widget: ScrolledText, text: object) -> None:
        widget.configure(state="normal")
        widget.delete("1.0", "end")
        widget.insert("1.0", str(text))
        widget.configure(state="disabled")

    def _clear_panes(self) -> None:
        for widget in (self.output, self.answer):
            widget.configure(state="normal")
            widget.delete("1.0", "end")
            widget.configure(state="disabled")

    def _finish(self, text: str, tone: str) -> None:
        self.busy = False
        self._set_busy(False)
        self._status(text, tone)

    def destroy(self) -> None:
        if self.temp_dir is not None:
            shutil.rmtree(self.temp_dir, ignore_errors=True)
        super().destroy()


def _make_crisp() -> None:
    if os.name != "nt":
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except (AttributeError, OSError):
        return


def main() -> None:
    _make_crisp()
    app = YikesApp()
    app.mainloop()


if __name__ == "__main__":
    main()
