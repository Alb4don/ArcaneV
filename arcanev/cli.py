from __future__ import annotations

import argparse
import logging
import pprint
import sys
import time
from collections.abc import Sequence
from pathlib import Path
from typing import TextIO

from .engine import (
    BACKENDS,
    DEFAULT_MAX_CYCLES,
    DEFAULT_TAPE_SIZE,
    Outcome,
    describe,
    execute,
)
from .errors import ArcaneVError, InvalidProgram, InvalidSetting
from .program import (
    INSTRUCTIONS,
    MAX_CYCLES,
    MAX_SOURCE_CHARS,
    MAX_TAPE_SIZE,
    UNSUPPORTED,
    check_setting,
    extract_instructions,
)

NAME = "ArcaneV"
EXIT_FAILED = 1
EXIT_PARTIAL = 3
EXIT_INTERRUPTED = 130


def read_source(path: Path) -> str:
    try:
        with path.open(encoding="utf-8") as source:
            return source.read(MAX_SOURCE_CHARS + 1)
    except UnicodeDecodeError:
        raise InvalidProgram("The program file is not UTF-8 text.") from None
    except OSError:
        raise InvalidProgram("The program file could not be read.") from None


def format_seconds(seconds: float) -> str:
    whole = round(seconds)
    if whole < 60:
        return f"{whole}s"
    minutes, rest = divmod(whole, 60)
    if minutes < 60:
        return f"{minutes}m{rest:02d}s"
    hours, minutes = divmod(minutes, 60)
    return f"{hours}h{minutes:02d}m"


def unsupported_notice(code: str) -> str | None:
    ignored = sum(code.count(symbol) for symbol in UNSUPPORTED)
    if not ignored:
        return None
    noun = "instruction" if ignored == 1 else "instructions"
    return f"{ignored} input/output {noun} (. or ,) not supported and skipped."


class Banner:
    def __init__(self, stream: TextIO, max_cycles: int) -> None:
        self.stream = stream
        self.live = stream.isatty()
        self.max_cycles = max_cycles
        self.started = time.monotonic()
        self.width = 0

    def show(self, code: str, tape_size: int, backend: str) -> None:
        count = sum(char in INSTRUCTIONS for char in code)
        rows = (
            ("program", f"{count} instructions"),
            ("tape", f"{tape_size} cells"),
            ("limit", f"{self.max_cycles} cycles"),
            (
                "backend",
                "nufhe" if backend == "nufhe" else "plaintext, nothing is encrypted",
            ),
        )
        print(NAME, file=self.stream)
        for label, value in rows:
            print(f"  {label:<8} {value}", file=self.stream)
        self.update("generating keys")

    def update(self, text: str) -> None:
        if self.live:
            self.stream.write("\r  " + text.ljust(self.width))
            self.stream.flush()
            self.width = max(self.width, len(text))

    def on_cycle(self, cycle: int) -> None:
        elapsed = time.monotonic() - self.started
        remaining = elapsed / cycle * (self.max_cycles - cycle)
        self.update(
            f"cycle {cycle}/{self.max_cycles}  "
            f"{format_seconds(elapsed)} elapsed  "
            f"{format_seconds(remaining)} left"
        )

    def finish(self) -> None:
        if self.live:
            self.stream.write("\n")
            self.stream.flush()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="arcanev",
        description="Run a Brainfuck program under fully homomorphic encryption.",
    )
    parser.add_argument("file", nargs="?", type=Path, help="Brainfuck source file")
    parser.add_argument(
        "--tape-size",
        type=int,
        default=DEFAULT_TAPE_SIZE,
        metavar="N",
        help=f"cells on the tape, 1 to {MAX_TAPE_SIZE} (default %(default)s)",
    )
    parser.add_argument(
        "--max-cycles",
        type=int,
        default=DEFAULT_MAX_CYCLES,
        metavar="N",
        help=f"cycles to run, 1 to {MAX_CYCLES} (default %(default)s)",
    )
    parser.add_argument(
        "--backend",
        choices=BACKENDS,
        default="nufhe",
        help="plaintext runs the same circuit without encryption",
    )
    parser.add_argument("--log-file", type=Path, help="append run events to this file")
    parser.add_argument("--gui", action="store_true", help="open the desktop window")
    return parser


def configure_log(path: Path | None) -> None:
    if path is None:
        return
    try:
        handler = logging.FileHandler(path, encoding="utf-8")
    except OSError:
        raise InvalidSetting("The log file could not be opened.") from None
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    logger = logging.getLogger("arcanev")
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)


def run_file(arguments: argparse.Namespace) -> int:
    code = read_source(arguments.file)
    extract_instructions(code)
    check_setting("Tape size", arguments.tape_size, MAX_TAPE_SIZE)
    check_setting("Cycle limit", arguments.max_cycles, MAX_CYCLES)

    banner = Banner(sys.stderr, arguments.max_cycles)
    banner.show(code, arguments.tape_size, arguments.backend)
    try:
        result = execute(
            code,
            arguments.tape_size,
            arguments.max_cycles,
            arguments.backend,
            on_cycle=banner.on_cycle,
        )
    finally:
        banner.finish()

    pprint.pprint(result.tape)
    notice = unsupported_notice(code)
    if notice:
        print(notice, file=sys.stderr)
    print(describe(result.outcome), file=sys.stderr)
    return 0 if result.outcome is Outcome.COMPLETED else EXIT_PARTIAL


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    arguments = parser.parse_args(argv)
    if arguments.file is None and not arguments.gui:
        parser.error("give a Brainfuck file, or use --gui")

    try:
        configure_log(arguments.log_file)
        if arguments.gui:
            from .gui import launch

            return launch(arguments)
        return run_file(arguments)
    except ArcaneVError as error:
        print(f"{NAME}: {error}", file=sys.stderr)
        return EXIT_FAILED
    except KeyboardInterrupt:
        print(f"{NAME}: interrupted, no result.", file=sys.stderr)
        return EXIT_INTERRUPTED
