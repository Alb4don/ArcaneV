from __future__ import annotations

from typing import TYPE_CHECKING, Any

from .context import Context

if TYPE_CHECKING:
    from .number import Number


class Bit:
    def __init__(self, ctx: Context, encrypted_bit: Any) -> None:
        self.ctx = ctx
        self.encrypted_bit = encrypted_bit

    @staticmethod
    def from_plaintext(bit: Any, ctx: Context, secret_key: Any) -> Bit:
        return Bit(ctx, ctx.encrypt(secret_key, [bit]))

    @staticmethod
    def constant(value: int, ctx: Context) -> Bit:
        return Bit(ctx, ctx.gate_constant(value))

    @staticmethod
    def from_number(number: Number) -> Bit:
        return number.encrypted_bit_array[-1]

    def decrypt(self, secret_key: Any) -> int:
        decrypted = self.ctx.decrypt(secret_key, self.encrypted_bit)
        while isinstance(decrypted, list):
            decrypted = decrypted[0]
        return int(decrypted)

    def __str__(self) -> str:
        return "Bit(encrypted)"

    def __and__(self, bit2: Bit) -> Bit:
        return Bit(self.ctx, self.ctx.gate_and(self.encrypted_bit, bit2.encrypted_bit))

    def __or__(self, bit2: Bit) -> Bit:
        return Bit(self.ctx, self.ctx.gate_or(self.encrypted_bit, bit2.encrypted_bit))

    def __xor__(self, bit2: Bit) -> Bit:
        return Bit(self.ctx, self.ctx.gate_xor(self.encrypted_bit, bit2.encrypted_bit))

    def __invert__(self) -> Bit:
        return Bit(self.ctx, self.ctx.gate_not(self.encrypted_bit))

    def nand(self, bit2: Bit) -> Bit:
        return Bit(self.ctx, self.ctx.gate_nand(self.encrypted_bit, bit2.encrypted_bit))

    def nor(self, bit2: Bit) -> Bit:
        return Bit(self.ctx, self.ctx.gate_nor(self.encrypted_bit, bit2.encrypted_bit))

    def mux(self, bit2: Bit, bit3: Bit) -> Bit:
        return Bit(
            self.ctx,
            self.ctx.gate_mux(
                self.encrypted_bit, bit2.encrypted_bit, bit3.encrypted_bit
            ),
        )
