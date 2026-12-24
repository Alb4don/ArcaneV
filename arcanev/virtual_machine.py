from __future__ import annotations

from collections.abc import Callable
from functools import reduce
from operator import or_
from typing import Any, NamedTuple

from .bit import Bit
from .context import Context
from .number import Number
from .program import MAX_INSTRUCTIONS, MAX_TAPE_SIZE, match_brackets
from .tape import Tape


class Instruction(NamedTuple):
    opcode: Number
    target: Number


def equals(left: Number, right: Number) -> Number:
    first, *rest = (~(left ^ right)).encrypted_bit_array
    return Number.from_bit(reduce(lambda acc, bit: acc & bit, rest, first))


def is_nonzero(number: Number) -> Number:
    return Number.from_bit(reduce(or_, number.encrypted_bit_array))


def select(flags: list[Number], numbers: list[Number]) -> Number:
    masked = [
        [Bit.from_number(flag) & bit for bit in number.encrypted_bit_array]
        for flag, number in zip(flags, numbers, strict=True)
    ]
    return Number([reduce(or_, column) for column in zip(*masked, strict=True)])


class VirtualMachine:
    def __init__(
        self,
        tape: Tape,
        encrypted_tape_indices: list[Number],
        encrypted_instruction_indices: list[Number],
        instruction_set: dict[str, Number],
        instructions: list[Instruction],
        instruction_ptr: Number,
        data_ptr: Number,
    ) -> None:
        if not tape.tape or len(tape.tape) != len(encrypted_tape_indices):
            raise ValueError("The tape needs one index per cell and at least one cell")
        if len(instructions) != len(encrypted_instruction_indices):
            raise ValueError("The program needs one index per instruction")
        if len(instructions) > MAX_INSTRUCTIONS or len(tape.tape) > MAX_TAPE_SIZE:
            raise ValueError("The program or tape is too large for 8-bit pointers")

        self.tape = tape
        self.instruction_set = instruction_set
        self.instructions = instructions
        self.instruction_ptr = instruction_ptr
        self.encrypted_tape_indices = encrypted_tape_indices
        self.encrypted_instruction_indices = encrypted_instruction_indices
        self.data_ptr = data_ptr

    def step(self) -> None:
        fetched = [
            equals(index, self.instruction_ptr)
            for index in self.encrypted_instruction_indices
        ]
        opcode = select(fetched, [item.opcode for item in self.instructions])
        target = select(fetched, [item.target for item in self.instructions])

        at_cell = [
            equals(index, self.data_ptr) for index in self.encrypted_tape_indices
        ]
        active = reduce(or_, fetched) & reduce(or_, at_cell)
        nonzero = reduce(
            or_,
            [
                at & is_nonzero(cell)
                for at, cell in zip(at_cell, self.tape.tape, strict=True)
            ],
        )

        decoded = {
            symbol: active & equals(opcode, code)
            for symbol, code in self.instruction_set.items()
        }

        for i, at in enumerate(at_cell):
            self.tape.tape[i] = (
                self.tape.tape[i]
                .increment(to_inc_flag=at & decoded["+"])
                .decrement(to_dec_flag=at & decoded["-"])
            )

        self.data_ptr = self.data_ptr.increment(to_inc_flag=decoded[">"]).decrement(
            to_dec_flag=decoded["<"]
        )

        jump = (decoded["["] & ~nonzero) | (decoded["]"] & nonzero)
        self.instruction_ptr = jump.mux(target, self.instruction_ptr).increment(
            to_inc_flag=active
        )

    def run(
        self,
        max_cycles: int = 50,
        on_cycle: Callable[[int], None] | None = None,
        should_stop: Callable[[], bool] | None = None,
    ) -> int:
        for cycle in range(1, max_cycles + 1):
            if should_stop is not None and should_stop():
                return cycle - 1
            if self.instructions:
                self.step()
            if on_cycle is not None:
                on_cycle(cycle)
        return max_cycles

    @staticmethod
    def compile(
        code: str, instruction_set: dict[str, Number], ctx: Context, secret_key: Any
    ) -> tuple[list[Instruction], list[Number]]:
        symbols = [char for char in code if char in instruction_set]
        if len(symbols) > MAX_INSTRUCTIONS:
            raise ValueError("The program is too large for an 8-bit pointer")
        jumps = match_brackets("".join(symbols))
        opcodes = {
            symbol: number.decrypt(secret_key, decimal=True)
            for symbol, number in instruction_set.items()
        }
        width = {
            symbol: len(number.encrypted_bit_array)
            for symbol, number in instruction_set.items()
        }

        instructions = [
            Instruction(
                Number.from_plaintext(
                    opcodes[symbol], ctx, secret_key, size=width[symbol]
                ),
                Number.from_plaintext(jumps.get(position, 0), ctx, secret_key),
            )
            for position, symbol in enumerate(symbols)
        ]
        indices = [
            Number.from_plaintext(position, ctx, secret_key)
            for position in range(len(symbols))
        ]
        return instructions, indices
