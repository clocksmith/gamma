#!/usr/bin/env python3
"""Run every unit check in this project. Standard library only.

    python3 run_checks.py

Each folder's tests run in their own process, so a seat's folder cannot import another's by accident.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FOLDERS = ("ledger", "cases", "sim", "checks", "score", "interface", "autonomous")


def main() -> int:
    failed = []
    for name in FOLDERS:
        folder = HERE / name
        if not folder.is_dir() or not any(folder.glob("test_*.py")):
            continue
        print(f"== {name}", flush=True)
        done = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", name, "-p", "test_*.py"], cwd=HERE)
        if done.returncode:
            failed.append(name)
    print("FAILED: " + ", ".join(failed) if failed else "all checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
