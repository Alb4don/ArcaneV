from abc import ABC, abstractmethod
from typing import Any


class Context(ABC):
    @abstractmethod
    def decrypt(self, secret_key: Any, number: Any) -> Any: ...

    @abstractmethod
    def encrypt(self, secret_key: Any, number: Any) -> Any: ...

    @abstractmethod
    def generate_context(self) -> Any: ...

    @abstractmethod
    def generate_keys(self) -> Any: ...

    @abstractmethod
    def gate_constant(self, value: int) -> Any: ...

    @abstractmethod
    def gate_mux(self, bit1: Any, bit2: Any, bit3: Any) -> Any: ...

    @abstractmethod
    def gate_nor(self, bit1: Any, bit2: Any) -> Any: ...

    @abstractmethod
    def gate_nand(self, bit1: Any, bit2: Any) -> Any: ...

    @abstractmethod
    def gate_and(self, bit1: Any, bit2: Any) -> Any: ...

    @abstractmethod
    def gate_or(self, bit1: Any, bit2: Any) -> Any: ...

    @abstractmethod
    def gate_xor(self, bit1: Any, bit2: Any) -> Any: ...

    @abstractmethod
    def gate_not(self, bit: Any) -> Any: ...
