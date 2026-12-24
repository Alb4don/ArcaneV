from __future__ import annotations

from typing import Any

from .bit import Bit
from .context import Context


class Number:
    def __init__(self, encrypted_bit_array: list[Bit]) -> None:
        self.encrypted_bit_array = encrypted_bit_array

    @staticmethod
    def from_plaintext(number: int, ctx: Context, secret: Any, size: int = 8) -> Number:
        return Number(
            [
                Bit.from_plaintext(bit, ctx, secret)
                for bit in Number.create_binary_array(number, size)
            ]
        )

    @staticmethod
    def from_bit(bit: Bit) -> Number:
        return Number([bit])

    @staticmethod
    def create_binary_array(number: int, size: int) -> list[list[int]]:
        binary: list[list[int]] = []

        while number > 0:
            binary.insert(0, [number % 2])
            number //= 2

        while len(binary) < size:
            binary.insert(0, [0])

        return binary[:size]

    def decrypt(self, secret: Any, decimal: bool = False) -> Any:
        output = [bit.decrypt(secret) for bit in self.encrypted_bit_array]
        if not decimal:
            return output

        value = 0
        for bit in output:
            value = value * 2 + bit
        return value

    def __do_operation(self, encrypted_bit_array: list[Bit], op: str) -> Number:
        iterate = encrypted_bit_array
        other = self.encrypted_bit_array
        folded: Bit | None = None

        if len(self.encrypted_bit_array) == 1:
            folded = other[0]
        elif len(encrypted_bit_array) == 1:
            iterate = self.encrypted_bit_array
            folded = encrypted_bit_array[0]
        elif len(encrypted_bit_array) != len(self.encrypted_bit_array):
            raise ValueError("Number objects must be the same size")

        output = []

        for i, bit1 in enumerate(iterate):
            bit2 = folded if folded is not None else other[i]

            if op == "&":
                result = bit1 & bit2
            elif op == "|":
                result = bit1 | bit2
            elif op == "^":
                result = bit1 ^ bit2
            else:
                raise ValueError(f"Invalid operation {op}")

            if folded is not None:
                folded = result
            else:
                output.append(result)

        if folded is not None:
            return Number.from_bit(folded)
        return Number(output)

    def __str__(self) -> str:
        return f"Number(size={len(self.encrypted_bit_array)})"

    def __and__(self, num: Number) -> Number:
        return self.__do_operation(num.encrypted_bit_array, "&")

    def __or__(self, num: Number) -> Number:
        return self.__do_operation(num.encrypted_bit_array, "|")

    def __xor__(self, num: Number) -> Number:
        return self.__do_operation(num.encrypted_bit_array, "^")

    def __invert__(self) -> Number:
        return Number([~bit for bit in self.encrypted_bit_array])

    def __add__(self, num: Number) -> Number:
        if len(self.encrypted_bit_array) != len(num.encrypted_bit_array):
            raise ValueError("Number objects must be the same size")

        carry = Bit.constant(0, self.encrypted_bit_array[0].ctx)
        output = []

        for bit_1, bit_2 in zip(
            reversed(self.encrypted_bit_array),
            reversed(num.encrypted_bit_array),
            strict=True,
        ):
            partial = bit_1 ^ bit_2
            output.append(partial ^ carry)
            carry = (bit_1 & bit_2) | (carry & partial)

        return Number(output[::-1])

    def __sub__(self, num: Number) -> Number:
        raise NotImplementedError("Subtraction is not yet implemented.")

    def __mul__(self, num: Number) -> Number:
        raise NotImplementedError("Multiply not yet implemented")

    def __truediv__(self, num: Number) -> Number:
        raise NotImplementedError("Divide not yet implemented")

    def mux(self, num1: Number, num2: Number) -> Number:
        len1 = len(self.encrypted_bit_array)
        len2 = len(num1.encrypted_bit_array)

        if len2 != len(num2.encrypted_bit_array):
            raise ValueError("Num1 and Num2 need to be the same size")

        if len1 not in (1, len2):
            raise ValueError(
                "Number must be either the same size as other inputs or of size 1"
            )

        selectors = self.encrypted_bit_array * (len2 if len1 == 1 else 1)

        return Number(
            [
                selector.mux(bit1, bit2)
                for selector, bit1, bit2 in zip(
                    selectors,
                    num1.encrypted_bit_array,
                    num2.encrypted_bit_array,
                    strict=True,
                )
            ]
        )

    def __flag(self, flag: Number | None) -> Bit:
        if flag is None:
            return Bit.constant(1, self.encrypted_bit_array[0].ctx)
        return Bit.from_number(flag)

    def increment(self, to_inc_flag: Number | None = None) -> Number:
        carry = self.__flag(to_inc_flag)
        output = []

        for bit_i in reversed(range(len(self.encrypted_bit_array))):
            bit = self.encrypted_bit_array[bit_i]
            output.append(bit ^ carry)
            if bit_i > 0:
                carry = bit & carry

        return Number(output[::-1])

    def decrement(self, to_dec_flag: Number | None = None) -> Number:
        borrow = self.__flag(to_dec_flag)
        output = []

        for bit_i in reversed(range(len(self.encrypted_bit_array))):
            bit = self.encrypted_bit_array[bit_i]
            output.append(bit ^ borrow)
            if bit_i > 0:
                borrow = ~bit & borrow

        return Number(output[::-1])
