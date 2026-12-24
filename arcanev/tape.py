from __future__ import annotations

from typing import Any

from .context import Context
from .number import Number


class Tape:
    def __init__(self, tape: list[Number] | None = None) -> None:
        self.tape: list[Number] = tape if tape is not None else []

    def add_cell(self, number: Number) -> None:
        self.tape.append(number)

    def decrypt_tape(self, secret_key: Any) -> list[int]:
        return [cell.decrypt(secret_key, decimal=True) for cell in self.tape]

    def generate_tape(self, size: int, ctx: Context, secret_key: Any) -> list[Number]:
        indices = []
        for position in range(size):
            self.add_cell(Number.from_plaintext(0, ctx, secret_key))
            indices.append(Number.from_plaintext(position, ctx, secret_key))
        return indices
