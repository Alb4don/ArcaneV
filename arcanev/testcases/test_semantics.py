import random
import unittest

from arcanev.contexts.FakeContext import FakeContext
from arcanev.engine import Outcome, execute
from arcanev.number import Number
from arcanev.testcases.reference import interpret

CASES = (
    ("three times three", "+++[>+++<-]>", 2, 50),
    ("readme example", "++[>+++<-]>>", 5, 50),
    ("empty program", "", 1, 5),
    ("comments only", "no instructions here", 1, 5),
    ("empty loop on zero", "[]", 1, 5),
    ("empty loop on nonzero never ends", "+[]", 1, 20),
    ("loop skipped on zero", "[+]+", 1, 10),
    ("loop after loop", "+[-][+]+", 1, 20),
    ("nested loops", "++[>++[>+<-]<-]", 3, 60),
    ("adjacent closing brackets", "+[[-]]", 1, 20),
    ("loop clears cell", "+++[-]", 1, 20),
    ("underflow", "-", 1, 3),
    ("overflow", "-+", 1, 3),
    ("overflow loop", "-[+]", 1, 10),
    ("left end", "+<+", 2, 10),
    ("right end", "+>>+", 2, 10),
    ("move off as last step", "+>", 1, 10),
    ("cycle limit", "+" * 60, 1, 50),
    ("exact cycle limit", "+" * 50, 1, 50),
    ("longest program", "+" * 255, 1, 300),
    ("largest tape", "+" + ">" * 9 + "-", 255, 12),
)


def random_program(source: random.Random, length: int) -> str:
    symbols: list[str] = []
    depth = 0
    while len(symbols) + depth < length:
        choice = source.choice("++--><[]")
        if choice == "[":
            depth += 1
        elif choice == "]":
            if depth == 0:
                continue
            depth -= 1
        symbols.append(choice)
    return "".join(symbols) + "]" * depth


class TestSemantics(unittest.TestCase):
    def compare(self, code: str, tape_size: int, max_cycles: int) -> Outcome:
        expected = interpret(code, tape_size, max_cycles)
        actual = execute(code, tape_size, max_cycles, "plaintext")
        self.assertEqual(actual.tape, expected.tape)
        self.assertEqual(actual.outcome.value, expected.outcome)
        return actual.outcome

    def test_known_programs(self) -> None:
        for name, code, tape_size, max_cycles in CASES:
            with self.subTest(name):
                self.compare(code, tape_size, max_cycles)

    def test_generated_programs(self) -> None:
        source = random.Random(20261223)
        outcomes = set()
        for _ in range(600):
            code = random_program(source, source.randint(0, 24))
            with self.subTest(code=code):
                outcomes.add(
                    self.compare(code, source.randint(1, 5), source.randint(1, 60))
                )
        self.assertEqual(
            outcomes, {Outcome.COMPLETED, Outcome.LEFT_TAPE, Outcome.OUT_OF_CYCLES}
        )

    def test_every_byte_increments_and_decrements(self) -> None:
        ctx = FakeContext()
        for value in range(256):
            number = Number.from_plaintext(value, ctx, None)
            self.assertEqual(
                number.increment().decrypt(None, decimal=True), (value + 1) % 256
            )
            self.assertEqual(
                number.decrement().decrypt(None, decimal=True), (value - 1) % 256
            )

    def test_stop_returns_partial_tape(self) -> None:
        seen: list[int] = []
        result = execute(
            "+++++",
            1,
            50,
            "plaintext",
            on_cycle=seen.append,
            should_stop=lambda: len(seen) == 2,
        )
        self.assertEqual(result.outcome, Outcome.STOPPED)
        self.assertEqual((result.tape, result.cycles), ([2], 2))

    def test_plaintext_gate_truth_tables(self) -> None:
        ctx = FakeContext()
        for a in (0, 1):
            self.assertEqual(ctx.gate_not(a), int(not a))
            for b in (0, 1):
                self.assertEqual(ctx.gate_nand(a, b), int(not (a and b)))
                self.assertEqual(ctx.gate_nor(a, b), int(not (a or b)))
                for c in (0, 1):
                    self.assertEqual(ctx.gate_mux(a, b, c), b if a else c)

    def test_unimplemented_arithmetic_raises_the_right_error(self) -> None:
        one = Number.from_plaintext(1, FakeContext(), None)
        for operation in (one.__sub__, one.__mul__, one.__truediv__):
            with self.assertRaises(NotImplementedError):
                operation(one)
