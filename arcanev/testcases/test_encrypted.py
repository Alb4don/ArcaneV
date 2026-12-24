import gc
import os
import unittest
from types import BuiltinFunctionType, FrameType, FunctionType, ModuleType
from typing import Any

from arcanev.engine import Outcome, build_machine, execute, make_context
from arcanev.testcases.reference import interpret

OPAQUE = (ModuleType, FunctionType, BuiltinFunctionType, FrameType, type)
PROGRAMS = (("[+]-", 1, 3), ("-+", 1, 2), ("+>+", 2, 3), ("<+", 1, 2))


def reachable(root: object) -> list[object]:
    seen: dict[int, object] = {}
    pending = [root]
    while pending:
        current = pending.pop()
        if id(current) in seen or isinstance(current, OPAQUE):
            continue
        seen[id(current)] = current
        pending.extend(gc.get_referents(current))
    return list(seen.values())


@unittest.skipUnless(
    os.environ.get("ARCANEV_ENCRYPTED_TESTS") == "1",
    "set ARCANEV_ENCRYPTED_TESTS=1 on a machine with an OpenCL device",
)
class TestEncrypted(unittest.TestCase):
    ctx: Any
    secret_key: Any

    @classmethod
    def setUpClass(cls) -> None:
        cls.ctx = make_context("nufhe")
        cls.secret_key = cls.ctx.generate_keys()

    def test_keys_come_from_the_operating_system_generator(self) -> None:
        self.assertEqual(type(self.ctx.ctx.rng).__name__, "SecureRNG")

    def test_secret_key_is_unreachable_from_the_machine(self) -> None:
        machine = build_machine("+-", 1, self.ctx, self.secret_key)
        objects = reachable(machine)
        hidden = {id(self.secret_key), id(self.secret_key.lwe_key)}
        self.assertTrue(any(item is self.ctx.cloud_key for item in objects))
        self.assertFalse(hidden.intersection(map(id, objects)))
        self.assertFalse(
            [item for item in objects if type(item).__name__ == "NuFHESecretKey"]
        )

    def test_equal_opcodes_have_different_ciphertexts(self) -> None:
        machine = build_machine("++", 1, self.ctx, self.secret_key)
        dumps = [
            bit.encrypted_bit.a.get().tobytes()
            for number in (
                machine.instruction_set["+"],
                *(item.opcode for item in machine.instructions),
            )
            for bit in number.encrypted_bit_array
        ]
        self.assertEqual(len(dumps), len(set(dumps)))

    def test_gate_truth_tables(self) -> None:
        def value(result: Any) -> int:
            return int(self.ctx.decrypt(self.secret_key, result)[0][0])

        bits = [self.ctx.encrypt(self.secret_key, [[bit]]) for bit in (0, 1)]
        for a in (0, 1):
            self.assertEqual(value(self.ctx.gate_constant(a)), a)
            self.assertEqual(value(self.ctx.gate_not(bits[a])), 1 - a)
            for b in (0, 1):
                pair = (bits[a], bits[b])
                self.assertEqual(value(self.ctx.gate_and(*pair)), a & b)
                self.assertEqual(value(self.ctx.gate_or(*pair)), a | b)
                self.assertEqual(value(self.ctx.gate_xor(*pair)), a ^ b)
                self.assertEqual(value(self.ctx.gate_nand(*pair)), 1 - (a & b))
                self.assertEqual(value(self.ctx.gate_nor(*pair)), 1 - (a | b))
                self.assertEqual(
                    value(self.ctx.gate_mux(bits[a], bits[b], bits[0])), b if a else 0
                )

    def test_programs_match_the_reference(self) -> None:
        for code, tape_size, max_cycles in PROGRAMS:
            with self.subTest(code):
                expected = interpret(code, tape_size, max_cycles)
                actual = execute(code, tape_size, max_cycles)
                self.assertEqual(actual.tape, expected.tape)
                self.assertEqual(actual.outcome, Outcome(expected.outcome))
