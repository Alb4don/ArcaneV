from typing import Any

from ..context import Context


class FakeContext(Context):
    def __init__(self, cloud_key: Any = None, ctx: Any = None) -> None:
        pass

    def decrypt(self, secret_key: Any, bit: Any) -> list[Any]:
        return bit if isinstance(bit, list) else [bit]

    def encrypt(self, secret_key: Any, bit: Any) -> Any:
        return bit

    def generate_context(self) -> None:
        return None

    def generate_keys(self) -> str:
        return "FakeContext"

    def convert_to_int(self, bit: Any) -> int:
        while isinstance(bit, list):
            bit = bit[0]
        return int(bit)

    def gate_constant(self, value: int) -> int:
        return int(bool(value))

    def gate_nand(self, bit1: Any, bit2: Any) -> int:
        return 1 - (self.convert_to_int(bit1) & self.convert_to_int(bit2))

    def gate_nor(self, bit1: Any, bit2: Any) -> int:
        return 1 - (self.convert_to_int(bit1) | self.convert_to_int(bit2))

    def gate_mux(self, bit1: Any, bit2: Any, bit3: Any) -> int:
        return self.convert_to_int(bit2 if self.convert_to_int(bit1) else bit3)

    def gate_and(self, bit1: Any, bit2: Any) -> int:
        return self.convert_to_int(bit1) & self.convert_to_int(bit2)

    def gate_or(self, bit1: Any, bit2: Any) -> int:
        return self.convert_to_int(bit1) | self.convert_to_int(bit2)

    def gate_xor(self, bit1: Any, bit2: Any) -> int:
        return self.convert_to_int(bit1) ^ self.convert_to_int(bit2)

    def gate_not(self, bit: Any) -> int:
        return 1 - self.convert_to_int(bit)
