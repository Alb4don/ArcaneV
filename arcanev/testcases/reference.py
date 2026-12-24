from typing import NamedTuple


class ReferenceResult(NamedTuple):
    tape: list[int]
    outcome: str
    cycles: int


def interpret(code: str, tape_size: int, max_cycles: int) -> ReferenceResult:
    program = [char for char in code if char in "+-<>[]"]
    tape = [0] * tape_size
    pointer = position = cycles = 0

    while cycles < max_cycles and position < len(program) and 0 <= pointer < tape_size:
        instruction = program[position]
        if instruction == "+":
            tape[pointer] = (tape[pointer] + 1) % 256
        elif instruction == "-":
            tape[pointer] = (tape[pointer] - 1) % 256
        elif instruction == ">":
            pointer += 1
        elif instruction == "<":
            pointer -= 1
        elif instruction == "[" and tape[pointer] == 0:
            position = scan(program, position, 1)
        elif instruction == "]" and tape[pointer] != 0:
            position = scan(program, position, -1)
        position += 1
        cycles += 1

    if not 0 <= pointer < tape_size:
        outcome = "left tape"
    elif position >= len(program):
        outcome = "completed"
    else:
        outcome = "out of cycles"
    return ReferenceResult(tape, outcome, cycles)


def scan(program: list[str], position: int, direction: int) -> int:
    depth = 0
    while True:
        depth += {"[": 1, "]": -1}.get(program[position], 0)
        if depth == 0:
            return position
        position += direction
