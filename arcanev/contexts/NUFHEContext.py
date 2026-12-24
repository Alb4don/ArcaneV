from typing import Any

import nufhe
import numpy

from ..context import Context
from ..errors import BackendUnavailable


class NUFHEContext(Context):
    def __init__(self, cloud_key: Any = None, ctx: Any = None) -> None:
        self.cloud_key = cloud_key
        self.ctx = ctx
        self.vm: Any = None

        if cloud_key and ctx:
            self.vm = ctx.make_virtual_machine(cloud_key)

    def decrypt(self, secret_key: Any, bit: Any) -> list[Any]:
        return numpy.asarray(self.ctx.decrypt(secret_key, bit)).tolist()

    def encrypt(self, secret_key: Any, bit: Any) -> Any:
        return self.ctx.encrypt(secret_key, bit)

    def generate_context(self) -> Any:
        if int(numpy.__version__.split(".")[0]) >= 2:
            raise BackendUnavailable("nufhe 0.0.3 needs NumPy older than version 2.")
        try:
            return nufhe.Context(rng=nufhe.SecureRNG())
        except Exception:
            raise BackendUnavailable(
                "No usable OpenCL or CUDA device was found for nufhe."
            ) from None

    def generate_keys(self) -> Any:
        ctx = self.generate_context()
        secret, cloud_key = ctx.make_key_pair()

        self.ctx = ctx
        self.cloud_key = cloud_key
        self.vm = ctx.make_virtual_machine(cloud_key)

        return secret

    def gate_constant(self, value: int) -> Any:
        return self.vm.gate_constant([[bool(value)]])

    def gate_nand(self, bit1: Any, bit2: Any) -> Any:
        return self.vm.gate_nand(bit1, bit2)

    def gate_nor(self, bit1: Any, bit2: Any) -> Any:
        return self.vm.gate_nor(bit1, bit2)

    def gate_mux(self, bit1: Any, bit2: Any, bit3: Any) -> Any:
        return self.vm.gate_mux(bit1, bit2, bit3)

    def gate_and(self, bit1: Any, bit2: Any) -> Any:
        return self.vm.gate_and(bit1, bit2)

    def gate_or(self, bit1: Any, bit2: Any) -> Any:
        return self.vm.gate_or(bit1, bit2)

    def gate_xor(self, bit1: Any, bit2: Any) -> Any:
        return self.vm.gate_xor(bit1, bit2)

    def gate_not(self, bit: Any) -> Any:
        return self.vm.gate_not(bit)
