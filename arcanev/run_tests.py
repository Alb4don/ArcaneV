import importlib
import sys
import unittest
from pathlib import Path

PACKAGE_DIR = Path(__file__).resolve().parent
LEGACY_MODULES = (
    "bit",
    "context",
    "contexts",
    "contexts.FakeContext",
    "number",
    "tape",
    "utils",
    "virtual_machine",
)


def alias_legacy_modules() -> None:
    for name in LEGACY_MODULES:
        sys.modules[name] = importlib.import_module(f"arcanev.{name}")


def discover() -> unittest.TestSuite:
    suite = unittest.TestSuite()
    for directory in sorted(PACKAGE_DIR.rglob("testcases")):
        if directory.is_dir():
            suite.addTest(
                unittest.TestLoader().discover(
                    str(directory), top_level_dir=str(PACKAGE_DIR.parent)
                )
            )
    return suite


def main() -> int:
    sys.path[:] = [
        entry for entry in sys.path if Path(entry or ".").resolve() != PACKAGE_DIR
    ]
    sys.path.insert(0, str(PACKAGE_DIR.parent))
    alias_legacy_modules()
    result = unittest.TextTestRunner().run(discover())
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    sys.exit(main())
