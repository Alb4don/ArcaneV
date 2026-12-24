import argparse
import time
import unittest

try:
    import tkinter as tk
except ImportError:
    tk = None  # type: ignore[assignment]


class TestWindow(unittest.TestCase):
    def setUp(self) -> None:
        if tk is None:
            self.skipTest("tkinter is not installed")
        try:
            self.root = tk.Tk()
        except tk.TclError:
            self.skipTest("no display")
        from arcanev.gui import Window

        self.window = Window(
            self.root,
            argparse.Namespace(
                file=None, tape_size=2, max_cycles=50, backend="plaintext"
            ),
        )
        self.addCleanup(self.window.close)

    def finish(self) -> None:
        deadline = time.monotonic() + 20
        while self.window.running and time.monotonic() < deadline:
            self.root.update()
            time.sleep(0.01)
        self.assertFalse(self.window.running)

    def test_banner_spells_the_name_in_letters_and_bits(self) -> None:
        banner = self.window.banner
        letters = [banner.itemcget(item, "text") for item in banner.columns]
        self.assertEqual("".join(letters), "ArcaneV")
        for index, char in enumerate("ArcaneV"):
            self.assertEqual(
                len(banner.find_withtag(f"on{index}")), ord(char).bit_count()
            )
            banner.select(index)
            self.assertEqual(
                banner.itemcget(banner.caption, "text"),
                f"{char} = {ord(char)} = {ord(char):08b}",
            )

    def test_run_shows_the_tape(self) -> None:
        self.window.start()
        self.finish()
        self.assertEqual(self.window.output.get("1.0", "end").split(), ["0:", "0", "9"])
        self.assertIn("not encrypted", self.window.message.cget("text"))

    def test_invalid_input_does_not_start_a_run(self) -> None:
        self.window.max_cycles.set("1e3")
        self.window.start()
        self.assertFalse(self.window.running)
        self.window.max_cycles.set("50")
        self.window.editor.insert("1.0", "]")
        self.window.start()
        self.assertFalse(self.window.running)

    def test_stop_ends_an_endless_loop(self) -> None:
        self.window.editor.delete("1.0", "end")
        self.window.editor.insert("1.0", "+[]")
        self.window.max_cycles.set("1000000")
        self.window.start()
        self.window.stop()
        self.finish()
        self.assertIn("stopped", self.window.message.cget("text"))
