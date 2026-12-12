"""Load the frozen Python wrapper explicitly alongside the native engine.so."""

import runpy
from pathlib import Path

api = runpy.run_path(str(Path(__file__).with_name("engine.py")))
apply, pack, measure, sha = [api[k] for k in ("apply", "pack", "measure", "sha")]
