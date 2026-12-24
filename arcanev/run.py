import sys
from pathlib import Path

if __package__ in (None, ""):
    package_dir = Path(__file__).resolve().parent
    sys.path = [
        entry for entry in sys.path if Path(entry or ".").resolve() != package_dir
    ]
    sys.path.insert(0, str(package_dir.parent))

    from arcanev.cli import main
    from arcanev.engine import run
else:
    from .cli import main
    from .engine import run

__all__ = ["main", "run"]

if __name__ == "__main__":
    sys.exit(main())
