"""Inicia a interface do OpenPeriferic (AGPL-3.0)."""
import runpy
import sys
from pathlib import Path


if __name__ == "__main__":
    pasta = Path(__file__).resolve().parent / "interface"
    sys.path.insert(0, str(pasta))
    runpy.run_path(str(pasta / "main.py"), run_name="__main__")
