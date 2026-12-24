from __future__ import annotations

import logging
import pprint
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from .context import Context
from .contexts.FakeContext import FakeContext
from .errors import (
    ArcaneVError,
    BackendUnavailable,
    ExecutionFailed,
    InvalidSetting,
)
from .number import Number
from .program import (
    MAX_CYCLES,
    MAX_TAPE_SIZE,
    check_setting,
    extract_instructions,
)
from .tape import Tape
from .virtual_machine import VirtualMachine

DEFAULT_TAPE_SIZE = 2
DEFAULT_MAX_CYCLES = 50
OPCODE_BITS = 3
OPCODES = {">": 1, "+": 2, "<": 3, "-": 4, "[": 5, "]": 6}
BACKENDS = ("nufhe", "plaintext")

logger = logging.getLogger("arcanev")
logger.addHandler(logging.NullHandler())


class Outcome(Enum):
    COMPLETED = "completed"
    OUT_OF_CYCLES = "out of cycles"
    LEFT_TAPE = "left tape"
    STOPPED = "stopped"


@dataclass(frozen=True)
class RunResult:
    tape: list[int] = field(repr=False)
    outcome: Outcome
    cycles: int
    seconds: float


def make_context(backend: str) -> Context:
    if backend == "plaintext":
        return FakeContext()
    if backend != "nufhe":
        raise InvalidSetting("The backend must be nufhe or plaintext.")
    try:
        from .contexts.NUFHEContext import NUFHEContext
    except ImportError:
        raise BackendUnavailable(
            "nufhe could not be loaded. Install the packages in requirements.txt."
        ) from None
    return NUFHEContext()


def execute(
    code: str,
    tape_size: int = DEFAULT_TAPE_SIZE,
    max_cycles: int = DEFAULT_MAX_CYCLES,
    backend: str = "nufhe",
    on_cycle: Callable[[int], None] | None = None,
    should_stop: Callable[[], bool] | None = None,
) -> RunResult:
    try:
        instructions = extract_instructions(code)
        check_setting("Tape size", tape_size, MAX_TAPE_SIZE)
        check_setting("Cycle limit", max_cycles, MAX_CYCLES)
        ctx = make_context(backend)
        logger.info(
            "run started backend=%s instructions=%d tape=%d cycles=%d",
            backend,
            len(instructions),
            tape_size,
            max_cycles,
        )
        result = _execute(
            instructions, tape_size, max_cycles, ctx, on_cycle, should_stop
        )
    except ArcaneVError as error:
        logger.warning("run rejected reason=%s", type(error).__name__)
        raise
    except Exception as error:
        logger.error("run failed reason=%s", type(error).__name__)
        raise ExecutionFailed(
            "The encrypted run failed. No result was produced."
        ) from None

    logger.info(
        "run finished backend=%s cycles=%d seconds=%.1f",
        backend,
        result.cycles,
        result.seconds,
    )
    return result


def _execute(
    code: str,
    tape_size: int,
    max_cycles: int,
    ctx: Context,
    on_cycle: Callable[[int], None] | None,
    should_stop: Callable[[], bool] | None,
) -> RunResult:
    started = time.monotonic()
    secret_key = ctx.generate_keys()
    machine = build_machine(code, tape_size, ctx, secret_key)
    cycles = machine.run(max_cycles, on_cycle, should_stop)

    tape = machine.tape.decrypt_tape(secret_key)
    position = machine.instruction_ptr.decrypt(secret_key, decimal=True)
    cell = machine.data_ptr.decrypt(secret_key, decimal=True)

    if cell >= tape_size:
        outcome = Outcome.LEFT_TAPE
    elif position >= len(code):
        outcome = Outcome.COMPLETED
    elif cycles < max_cycles:
        outcome = Outcome.STOPPED
    else:
        outcome = Outcome.OUT_OF_CYCLES

    return RunResult(tape, outcome, cycles, time.monotonic() - started)


def build_machine(
    code: str, tape_size: int, ctx: Context, secret_key: Any
) -> VirtualMachine:
    tape = Tape()
    tape_indices = tape.generate_tape(tape_size, ctx, secret_key)
    instruction_set = {
        symbol: Number.from_plaintext(opcode, ctx, secret_key, size=OPCODE_BITS)
        for symbol, opcode in OPCODES.items()
    }
    instructions, instruction_indices = VirtualMachine.compile(
        code, instruction_set, ctx, secret_key
    )
    return VirtualMachine(
        tape,
        tape_indices,
        instruction_indices,
        instruction_set,
        instructions,
        Number.from_plaintext(0, ctx, secret_key),
        Number.from_plaintext(0, ctx, secret_key),
    )


def run(
    code: str,
    tape_size: int = DEFAULT_TAPE_SIZE,
    max_cycles: int = DEFAULT_MAX_CYCLES,
    backend: str = "nufhe",
) -> None:
    result = execute(code, tape_size, max_cycles, backend)
    pprint.pprint(result.tape)
    if result.outcome is not Outcome.COMPLETED:
        print(describe(result.outcome), file=sys.stderr)


def describe(outcome: Outcome) -> str:
    return {
        Outcome.COMPLETED: "The program finished.",
        Outcome.OUT_OF_CYCLES: (
            "The cycle limit was reached before the program finished. "
            "The tape is a partial result."
        ),
        Outcome.LEFT_TAPE: (
            "The program moved past the end of the tape and halted there. "
            "Try a larger tape."
        ),
        Outcome.STOPPED: (
            "The run was stopped before the program finished. "
            "The tape is a partial result."
        ),
    }[outcome]
