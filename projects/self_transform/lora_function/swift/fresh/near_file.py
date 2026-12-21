"""A compact file on the 60 nearby questions, with #7's worker unchanged. usage: near_file.py OUT FOLDER

ask.py, its decoder and the model loader are byte for byte the files #7's stock run uses, so these answers pair with stock1's near
and near-think answers. Only what goes into the weights differs: in place of ask.py's installer, the file is written into the stored
float32 weights in whole steps of 2**-23 (compact.py) and taken out again, and every matrix it names must then hold its bits from
before. ask.py hashes FOLDER/adapter_model.safetensors into its receipt, so FOLDER holds the file under that name.
"""
import argparse
from pathlib import Path
import sys

import ask
import compact


class Written:
    """The file written in on entry and taken out on exit, its bits checked."""

    def __init__(self, layers, edit):
        self.layers, self.edit = layers, edit

    def __enter__(self):
        self.before = compact.fingerprint(self.layers, self.edit)
        moved = compact.apply(self.layers, self.edit, +1)
        after = compact.fingerprint(self.layers, self.edit)
        if not moved['moved'] or all(after[k] == self.before[k] for k in self.edit):
            raise RuntimeError('the file changed nothing')
        return self

    def __exit__(self, *_):
        compact.apply(self.layers, self.edit, -1)
        after = compact.fingerprint(self.layers, self.edit)
        if any(after[k] != self.before[k] for k in self.edit):
            raise RuntimeError('edit bits after undo')


def load(folder, sites):
    edit = compact.unpack((Path(folder)/'adapter_model.safetensors').read_bytes())
    if not edit or not {site for _, site in edit} <= set(sites):
        raise ValueError('sites')
    return edit


def patch():
    ask.adapter.load, ask.adapter.Installed = load, Written


if __name__ == '__main__':
    out, folder = sys.argv[1:]
    patch()
    ask.execute(argparse.Namespace(output=Path(out), arms=['near', 'near-think'], adapter=Path(folder), gate=False, masks=['111'],
                                   count=False))
