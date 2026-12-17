"""Materialize the file inventory before checking its length. Preserve the original verifier."""
import sys
from pathlib import Path
from runpy import run_path
import prepare
original=prepare.unique
prepare.unique=lambda rows:original(list(rows))
run_path(str(Path(__file__).with_name('audit.py')),run_name='__main__')
