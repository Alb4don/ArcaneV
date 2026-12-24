from __future__ import annotations

import argparse
import queue
import threading
import time
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, font
from typing import Any, Literal

from .cli import NAME, format_seconds, read_source, unsupported_notice
from .engine import BACKENDS, Outcome, RunResult, describe, execute
from .errors import ArcaneVError, BackendUnavailable, InvalidSetting
from .program import (
    MAX_CYCLES,
    MAX_TAPE_SIZE,
    check_setting,
    extract_instructions,
)

PAPER = "#ffffea"
STRIP = "#eaffff"
RULE = "#99994c"
INK = "#000000"
MARK = "#00007a"
FAULT = "#a00000"
EXAMPLE = "+++[>+++<-]>"
CELLS_PER_ROW = 8
IDLE_STATUS = {
    "nufhe": "Brainfuck on encrypted bits",
    "plaintext": "Plaintext simulation,\nnothing is encrypted",
}
POLL_MS = 80


class Banner(tk.Canvas):
    COLUMN = 38
    DOT = 9
    MARGIN = 16

    def __init__(self, parent: tk.Misc, family: str) -> None:
        super().__init__(
            parent,
            height=152,
            background=STRIP,
            highlightthickness=1,
            highlightbackground=STRIP,
            highlightcolor=MARK,
            takefocus=True,
        )
        self.family = family
        self.status = ""
        self.selected: int | None = None
        self.caption = self.create_text(
            self.MARGIN * 2 + self.COLUMN * len(NAME),
            32,
            anchor="w",
            font=(family, 12),
            fill=INK,
        )
        self.columns = [self.draw_letter(i, char) for i, char in enumerate(NAME)]
        self.bind("<Motion>", lambda event: self.select(self.column_at(event.x)))
        self.bind("<Leave>", lambda _: self.select(None))
        self.bind("<FocusOut>", lambda _: self.select(None))
        self.bind("<Left>", lambda _: self.move(-1))
        self.bind("<Right>", lambda _: self.move(1))
        self.refresh()

    def draw_letter(self, index: int, char: str) -> int:
        center = self.MARGIN + self.COLUMN * index + self.COLUMN // 2
        letter = self.create_text(
            center, 32, text=char, font=(self.family, 30, "bold"), fill=INK
        )
        for row, bit in enumerate(f"{ord(char):08b}"):
            top = 58 + row * (self.DOT + 2)
            self.create_rectangle(
                center - self.DOT // 2,
                top,
                center + self.DOT // 2,
                top + self.DOT - 1,
                fill=INK if bit == "1" else STRIP,
                outline=INK if bit == "1" else RULE,
                tags=(f"bits{index}", f"on{index}" if bit == "1" else "off"),
            )
        return letter

    def column_at(self, x: int) -> int | None:
        index = (x - self.MARGIN) // self.COLUMN
        return index if 0 <= index < len(NAME) else None

    def move(self, offset: int) -> None:
        current = -1 if self.selected is None and offset > 0 else self.selected or 0
        self.select((current + offset) % len(NAME))

    def select(self, index: int | None) -> None:
        if index != self.selected:
            self.selected = index
            self.refresh()

    def set_status(self, text: str) -> None:
        self.status = text
        self.refresh()

    def refresh(self) -> None:
        for index, letter in enumerate(self.columns):
            color = MARK if index == self.selected else INK
            self.itemconfigure(letter, fill=color)
            self.itemconfigure(f"on{index}", fill=color, outline=color)
        text = self.status
        if self.selected is not None:
            char = NAME[self.selected]
            text = f"{char} = {ord(char)} = {ord(char):08b}"
        self.itemconfigure(self.caption, text=text)


class Window:
    def __init__(self, root: tk.Tk, arguments: argparse.Namespace) -> None:
        self.root = root
        self.events: queue.Queue[tuple[str, Any]] = queue.Queue()
        self.stop_requested = threading.Event()
        self.running = False
        self.started = 0.0
        self.cycle_ended = 0.0
        self.cycles = 0
        self.total = 0

        root.title(NAME)
        root.configure(background=PAPER)
        root.minsize(640, 540)
        family = self.pick_family()
        self.text_font = (family, 12)

        self.banner = Banner(root, family)
        self.banner.pack(fill="x")
        self.rule()

        self.tape_size = tk.StringVar(value=str(arguments.tape_size))
        self.max_cycles = tk.StringVar(value=str(arguments.max_cycles))
        self.backend = tk.StringVar(value=arguments.backend)
        self.backend.trace_add("write", self.show_idle_status)
        self.show_idle_status()
        self.build_controls()
        self.rule()

        self.message = self.make_label()
        self.message.pack(side="bottom", fill="x")
        self.editor = self.make_text(height=8)
        self.editor.pack(fill="both", expand=True)
        self.note = self.make_label()
        self.note.pack(fill="x")
        self.rule()

        self.output = self.make_text(height=7)
        self.output.configure(state="disabled")
        self.output.pack(fill="both", expand=True)

        self.editor.insert(
            "1.0", read_source(arguments.file) if arguments.file else EXAMPLE
        )
        self.editor.edit_modified(False)
        self.editor.bind("<<Modified>>", self.on_edit)
        self.editor.bind("<Tab>", self.focus_next)
        root.bind("<F5>", lambda _: self.start())
        root.bind("<Escape>", lambda _: self.stop())
        self.editor.bind("<Control-o>", self.on_open_key)
        root.bind("<Control-o>", self.on_open_key)
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.check_program()
        self.show_message("The decrypted tape appears here after a run.")
        self.editor.focus_set()

    @staticmethod
    def pick_family() -> str:
        installed = set(font.families())
        for family in ("Consolas", "Menlo", "DejaVu Sans Mono", "Liberation Mono"):
            if family in installed:
                return family
        return str(font.nametofont("TkFixedFont").actual("family"))

    def rule(self) -> None:
        tk.Frame(self.root, height=1, background=RULE).pack(fill="x")

    def make_text(self, height: int) -> tk.Text:
        return tk.Text(
            self.root,
            height=height,
            width=72,
            font=self.text_font,
            background=PAPER,
            foreground=INK,
            insertbackground=INK,
            selectbackground="#eeee9e",
            selectforeground=INK,
            relief="flat",
            highlightthickness=1,
            highlightbackground=PAPER,
            highlightcolor=MARK,
            padx=16,
            pady=10,
            undo=True,
            wrap="char",
        )

    def make_label(self) -> tk.Label:
        label = tk.Label(
            self.root,
            anchor="w",
            justify="left",
            font=(self.text_font[0], 10),
            background=PAPER,
            foreground=INK,
            padx=16,
            pady=6,
        )
        label.bind(
            "<Configure>",
            lambda event: label.configure(wraplength=max(event.width - 32, 100)),
        )
        return label

    def build_controls(self) -> None:
        strip = tk.Frame(self.root, background=STRIP, padx=12, pady=7)
        strip.pack(fill="x")
        look: dict[str, Any] = {
            "font": (self.text_font[0], 11),
            "background": STRIP,
            "foreground": INK,
        }
        flat: dict[str, Any] = {
            **look,
            "activebackground": "#c4f0f0",
            "disabledforeground": "#5c7070",
            "relief": "flat",
            "borderwidth": 0,
            "highlightthickness": 1,
            "highlightbackground": STRIP,
            "highlightcolor": MARK,
            "padx": 8,
            "pady": 3,
        }

        self.run_button = tk.Button(strip, text="Run", command=self.start, **flat)
        self.stop_button = tk.Button(
            strip, text="Stop", command=self.stop, state="disabled", **flat
        )
        self.open_button = tk.Button(strip, text="Open", command=self.open_file, **flat)
        for button in (self.run_button, self.stop_button, self.open_button):
            button.pack(side="left")

        self.inputs: list[tk.Widget] = []
        for text, variable, limit in (
            ("Cells", self.tape_size, MAX_TAPE_SIZE),
            ("Cycles", self.max_cycles, MAX_CYCLES),
        ):
            tk.Label(strip, text=text, **look).pack(side="left", padx=(18, 4))
            entry = tk.Spinbox(
                strip,
                from_=1,
                to=limit,
                textvariable=variable,
                width=7,
                font=(self.text_font[0], 11),
                background=PAPER,
                foreground=INK,
                buttonbackground=STRIP,
                disabledbackground=STRIP,
                disabledforeground="#5c7070",
                relief="flat",
                highlightthickness=1,
                highlightbackground=RULE,
                highlightcolor=MARK,
            )
            entry.pack(side="left")
            self.inputs.append(entry)

        menu = tk.OptionMenu(strip, self.backend, *BACKENDS)
        menu.configure(**flat, indicatoron=True)
        menu["menu"].configure(
            font=(self.text_font[0], 11), background=PAPER, foreground=INK
        )
        menu.pack(side="right")
        self.inputs.append(menu)

    def source(self) -> str:
        return self.editor.get("1.0", "end-1c")

    def on_edit(self, _: tk.Event[tk.Text]) -> None:
        if self.editor.edit_modified():
            self.editor.edit_modified(False)
            self.check_program()

    def focus_next(self, event: tk.Event[tk.Text]) -> str:
        following = event.widget.tk_focusNext()
        if following is not None:
            following.focus_set()
        return "break"

    def on_open_key(self, _: tk.Event[tk.Misc]) -> str:
        self.open_file()
        return "break"

    def check_program(self) -> None:
        code = self.source()
        try:
            count = len(extract_instructions(code))
        except ArcaneVError as error:
            self.note.configure(text=str(error), foreground=FAULT)
            return
        noun = "instruction" if count == 1 else "instructions"
        notice = unsupported_notice(code)
        self.note.configure(
            text=f"{count} {noun}." + (f" {notice}" if notice else ""), foreground=INK
        )

    def open_file(self) -> None:
        if self.running:
            return
        chosen = filedialog.askopenfilename(
            parent=self.root,
            title="Open program",
            filetypes=(("Brainfuck", "*.bf *.b"), ("All files", "*")),
        )
        if not chosen:
            return
        try:
            code = read_source(Path(chosen))
        except ArcaneVError as error:
            self.show_message(str(error), fault=True)
            return
        self.editor.delete("1.0", "end")
        self.editor.insert("1.0", code)

    @staticmethod
    def parse(name: str, text: str, maximum: int) -> int:
        cleaned = text.strip()
        if not (cleaned.isascii() and cleaned.isdigit()) or len(cleaned) > 9:
            raise InvalidSetting(f"{name} must be between 1 and {maximum}.")
        return check_setting(name, int(cleaned), maximum)

    def start(self) -> None:
        if self.running:
            return
        code = self.source()
        try:
            extract_instructions(code)
            tape_size = self.parse("Tape size", self.tape_size.get(), MAX_TAPE_SIZE)
            self.total = self.parse("Cycle limit", self.max_cycles.get(), MAX_CYCLES)
        except ArcaneVError as error:
            self.show_output("")
            self.show_message(str(error), fault=True)
            return

        self.stop_requested.clear()
        self.cycles = 0
        self.started = time.monotonic()
        self.set_running(True)
        self.show_output("")
        backend = self.backend.get()
        self.show_message(
            "Plaintext backend: nothing in this run is encrypted."
            if backend == "plaintext"
            else "Running encrypted."
        )
        threading.Thread(
            target=self.work,
            args=(code, tape_size, self.total, backend),
            daemon=True,
        ).start()
        self.poll()

    def work(self, code: str, tape_size: int, max_cycles: int, backend: str) -> None:
        try:
            result = execute(
                code,
                tape_size,
                max_cycles,
                backend,
                on_cycle=lambda cycle: self.events.put(("cycle", cycle)),
                should_stop=self.stop_requested.is_set,
            )
        except ArcaneVError as error:
            self.events.put(("error", str(error)))
        else:
            self.events.put(("result", (result, backend)))

    def poll(self) -> None:
        while True:
            try:
                kind, value = self.events.get_nowait()
            except queue.Empty:
                break
            if kind == "cycle":
                self.cycles = value
                self.cycle_ended = time.monotonic()
            elif kind == "error":
                self.set_running(False)
                self.show_message(value, fault=True)
            else:
                self.set_running(False)
                self.show_result(*value)
        if self.running:
            self.show_progress()
            self.root.after(POLL_MS, self.poll)

    def show_progress(self) -> None:
        elapsed = time.monotonic() - self.started
        if self.cycles == 0:
            text = f"first cycle, {format_seconds(elapsed)}"
        else:
            pace = (self.cycle_ended - self.started) / self.cycles
            remaining = max(pace * self.total - elapsed, 0)
            text = (
                f"cycle {self.cycles} of {self.total}\n"
                f"about {format_seconds(remaining)} left"
            )
        self.banner.set_status(text)

    def stop(self) -> None:
        if self.running and not self.stop_requested.is_set():
            self.stop_requested.set()
            self.stop_button.configure(state="disabled")
            self.show_message("Stopping after the current cycle.")

    def set_running(self, running: bool) -> None:
        self.running = running
        idle: Literal["disabled", "normal"] = "disabled" if running else "normal"
        self.run_button.configure(state=idle)
        self.open_button.configure(state=idle)
        self.stop_button.configure(state="normal" if running else "disabled")
        self.editor.configure(state=idle)
        for widget in self.inputs:
            widget.configure(state=idle)  
        if not running:
            self.show_idle_status()

    def show_idle_status(self, *_: str) -> None:
        self.banner.set_status(IDLE_STATUS[self.backend.get()])

    def show_result(self, result: RunResult, backend: str) -> None:
        rows = []
        for start in range(0, len(result.tape), CELLS_PER_ROW):
            values = result.tape[start : start + CELLS_PER_ROW]
            rows.append(f"{start:>4}: " + " ".join(f"{value:>4}" for value in values))
        self.show_output("\n".join(rows))
        source = "" if backend == "nufhe" else " Plaintext backend, not encrypted."
        self.show_message(
            f"{describe(result.outcome)} {result.cycles} cycles in "
            f"{format_seconds(result.seconds)}.{source}",
            fault=result.outcome is not Outcome.COMPLETED,
        )

    def show_output(self, text: str) -> None:
        self.output.configure(state="normal")
        self.output.delete("1.0", "end")
        self.output.insert("1.0", text)
        self.output.configure(state="disabled")

    def show_message(self, text: str, fault: bool = False) -> None:
        self.message.configure(text=text, foreground=FAULT if fault else INK)

    def close(self) -> None:
        self.stop_requested.set()
        self.root.destroy()


def launch(arguments: argparse.Namespace) -> int:
    try:
        root = tk.Tk(className=NAME)
    except tk.TclError:
        raise BackendUnavailable("No display is available for the window.") from None
    root.withdraw()
    Window(root, arguments)
    root.deiconify()
    root.mainloop()
    return 0
