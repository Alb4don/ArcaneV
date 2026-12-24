import contextlib
import io
import logging
import random
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

from arcanev import cli, engine
from arcanev.contexts.FakeContext import FakeContext
from arcanev.engine import OPCODES, build_machine, execute
from arcanev.errors import (
    ArcaneVError,
    ExecutionFailed,
    InvalidProgram,
    InvalidSetting,
)


class TraceContext(FakeContext):
    def __init__(self) -> None:
        super().__init__()
        self.trace: list[str] = []
        self.sealed = False

    def encrypt(self, secret_key: Any, bit: Any) -> Any:
        if self.sealed:
            raise AssertionError("encrypt called during execution")
        return super().encrypt(secret_key, bit)

    def decrypt(self, secret_key: Any, bit: Any) -> list[Any]:
        if self.sealed:
            raise AssertionError("decrypt called during execution")
        return super().decrypt(secret_key, bit)

    def gate_and(self, bit1: Any, bit2: Any) -> int:
        self.trace.append("and")
        return super().gate_and(bit1, bit2)

    def gate_or(self, bit1: Any, bit2: Any) -> int:
        self.trace.append("or")
        return super().gate_or(bit1, bit2)

    def gate_xor(self, bit1: Any, bit2: Any) -> int:
        self.trace.append("xor")
        return super().gate_xor(bit1, bit2)

    def gate_not(self, bit: Any) -> int:
        self.trace.append("not")
        return super().gate_not(bit)

    def gate_mux(self, bit1: Any, bit2: Any, bit3: Any) -> int:
        self.trace.append("mux")
        return super().gate_mux(bit1, bit2, bit3)


def sealed_trace(code: str) -> list[str]:
    ctx = TraceContext()
    machine = build_machine(code, 3, ctx, None)
    ctx.sealed = True
    machine.run(12)
    return ctx.trace


class TestSecrecy(unittest.TestCase):
    def test_execution_never_encrypts_or_decrypts(self) -> None:
        self.assertTrue(sealed_trace("+[>+<-]"))

    def test_gate_sequence_depends_only_on_public_sizes(self) -> None:
        traces = [
            sealed_trace(code) for code in ("+[>+<-]", "[[[-]]]", ">>>>>>>", "-------")
        ]
        for trace in traces[1:]:
            self.assertEqual(trace, traces[0])

    def test_program_shares_no_ciphertext_with_the_instruction_set(self) -> None:
        machine = build_machine("++[>+<-]", 2, FakeContext(), None)
        lookup = {
            id(bit.encrypted_bit)
            for number in machine.instruction_set.values()
            for bit in number.encrypted_bit_array
        }
        used = [
            id(bit.encrypted_bit)
            for item in machine.instructions
            for number in item
            for bit in number.encrypted_bit_array
        ]
        self.assertFalse(lookup.intersection(used))
        self.assertEqual(len(used), len(set(used)))

    def test_opcodes_are_distinct_and_reserve_zero(self) -> None:
        self.assertEqual(len(set(OPCODES.values())), len(OPCODES))
        self.assertNotIn(0, OPCODES.values())


class TestValidation(unittest.TestCase):
    def test_programs_are_rejected_before_keys_exist(self) -> None:
        for code in ("[", "]", "][", "[[]", "+" * 256, None, 7, b"+", "x" * 1_000_001):
            with (
                self.subTest(str(code)[:20]),
                mock.patch.object(engine, "make_context") as make_context,
            ):
                with self.assertRaises(InvalidProgram):
                    execute(code, 1, 1, "plaintext")  # type: ignore[arg-type]
                make_context.assert_not_called()

    def test_settings_are_rejected(self) -> None:
        for value in (0, -1, 256, 1.5, "2", None, True):
            with self.subTest(value), self.assertRaises(InvalidSetting):
                execute("+", value, 1, "plaintext")  # type: ignore[arg-type]
        for value in (0, -1, 1_000_001, True):
            with self.subTest(value), self.assertRaises(InvalidSetting):
                execute("+", 1, value, "plaintext")
        with self.assertRaises(InvalidSetting):
            execute("+", 1, 1, "unknown")

    def test_machine_rejects_sizes_its_pointers_cannot_address(self) -> None:
        for code, tape_size in (("+" * 256, 1), ("+", 256)):
            with self.subTest(tape_size), self.assertRaises(ValueError):
                build_machine(code, tape_size, FakeContext(), None)

    def test_random_text_never_escapes_the_error_boundary(self) -> None:
        source = random.Random(7)
        for _ in range(500):
            code = "".join(
                chr(
                    source.choice(
                        (source.randrange(0xD800), ord(source.choice("[]+-<>")))
                    )
                )
                for _ in range(source.randint(0, 40))
            )
            with contextlib.suppress(ArcaneVError):
                execute(code, 2, 5, "plaintext")


class TestDisclosure(unittest.TestCase):
    def test_unexpected_errors_are_replaced_and_logged_without_details(self) -> None:
        with (
            mock.patch.object(
                FakeContext, "generate_keys", side_effect=RuntimeError("secret detail")
            ),
            self.assertLogs("arcanev", logging.INFO) as logs,
            self.assertRaises(ExecutionFailed) as caught,
        ):
            execute("+-+-+", 1, 1, "plaintext")
        text = str(caught.exception) + "".join(logs.output)
        self.assertNotIn("secret detail", text)
        self.assertNotIn("+-+-+", text)
        self.assertTrue(caught.exception.__suppress_context__)

    def test_log_and_repr_omit_program_and_tape(self) -> None:
        with self.assertLogs("arcanev", logging.INFO) as logs:
            result = execute("+++", 1, 5, "plaintext")
        self.assertNotIn("+++", "".join(logs.output))
        self.assertNotIn("[3]", "".join(logs.output))
        self.assertNotIn("[3]", repr(result))


class TestCommandLine(unittest.TestCase):
    def call(self, *arguments: str) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli.main(arguments)
        return code, out.getvalue(), err.getvalue()

    def call_program(self, source: bytes, *arguments: str) -> tuple[int, str, str]:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "program.bf"
            path.write_bytes(source)
            return self.call(str(path), "--backend", "plaintext", *arguments)

    def test_result_is_the_only_standard_output(self) -> None:
        code, out, err = self.call_program(b"+++[>+++<-]>")
        self.assertEqual((code, out), (0, "[0, 9]\n"))
        self.assertTrue(err.startswith("ArcaneV\n"))

    def test_partial_results_have_their_own_exit_code(self) -> None:
        self.assertEqual(self.call_program(b"+" * 60)[0], cli.EXIT_PARTIAL)
        self.assertEqual(self.call_program(b"<")[0], cli.EXIT_PARTIAL)

    def test_failures_are_one_line(self) -> None:
        for result in (
            self.call_program(b"["),
            self.call_program(b"\xff\xfe"),
            self.call_program(b"+", "--tape-size", "0"),
            self.call("missing.bf"),
        ):
            code, out, err = result
            self.assertEqual((code, out), (cli.EXIT_FAILED, ""))
            self.assertEqual(err.count("\n"), 1)
            self.assertNotIn("Traceback", err)

    def test_skipped_input_and_output_is_reported(self) -> None:
        self.assertIn("2 input/output instructions", self.call_program(b"+.,")[2])

    def test_interrupt_is_clean(self) -> None:
        with mock.patch.object(cli, "execute", side_effect=KeyboardInterrupt):
            code, out, err = self.call_program(b"+")
        self.assertEqual((code, out), (cli.EXIT_INTERRUPTED, ""))
        self.assertNotIn("Traceback", err)
