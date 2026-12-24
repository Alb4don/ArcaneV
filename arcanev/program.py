from __future__ import annotations

from .errors import InvalidProgram, InvalidSetting

INSTRUCTIONS = "+-><[]"
UNSUPPORTED = ".,"
MAX_INSTRUCTIONS = 255
MAX_TAPE_SIZE = 255
MAX_CYCLES = 1_000_000
MAX_SOURCE_CHARS = 1_000_000


def match_brackets(instructions: str) -> dict[int, int]:
    pairs: dict[int, int] = {}
    pending: list[int] = []

    for position, instruction in enumerate(instructions):
        if instruction == "[":
            pending.append(position)
        elif instruction == "]":
            if not pending:
                raise InvalidProgram(f"Instruction {position + 1} is a ] with no [.")
            opening = pending.pop()
            pairs[opening] = position
            pairs[position] = opening

    if pending:
        raise InvalidProgram(f"Instruction {pending[-1] + 1} is a [ with no ].")
    return pairs


def extract_instructions(code: object) -> str:
    if not isinstance(code, str):
        raise InvalidProgram("The program must be text.")
    if len(code) > MAX_SOURCE_CHARS:
        raise InvalidProgram(
            f"The source is longer than {MAX_SOURCE_CHARS} characters."
        )

    instructions = "".join(char for char in code if char in INSTRUCTIONS)
    if len(instructions) > MAX_INSTRUCTIONS:
        raise InvalidProgram(
            f"The program has {len(instructions)} instructions; "
            f"the limit is {MAX_INSTRUCTIONS}."
        )
    match_brackets(instructions)
    return instructions


def check_setting(name: str, value: object, maximum: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise InvalidSetting(f"{name} must be a whole number.")
    if not 1 <= value <= maximum:
        raise InvalidSetting(f"{name} must be between 1 and {maximum}.")
    return value
