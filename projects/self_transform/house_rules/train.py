"""PLAN.md's step 3: the odd-one-out trainer with the desk's messages for rows. usage: train.py DATA OUT [--check], and environment as there. ODD names that train.py, VERSE the verse one."""
import importlib.util
import os
from pathlib import Path
import sys

data, out = (Path(x).resolve() for x in sys.argv[1:3])  # first of all, because the engine changes the working folder


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


if __name__ == '__main__':
    verse = load('verse_train', os.environ['VERSE'])
    odd = verse.odd
    odd.LEVEL, odd.EVERY = '0', 25  # the level that quick.py writes for "none", and how often the loss on the messages held back is taken
    tok = odd.wgsl.attach()
    odd.rows, odd.batches, odd.wgsl.attach = verse.rows, verse.batches, lambda: tok
    odd.main(data, out, '--check' in sys.argv)
