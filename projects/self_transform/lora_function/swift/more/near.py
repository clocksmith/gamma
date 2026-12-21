"""Swift rank 4 on the 60 nearby questions, with #7's worker unchanged. usage: near.py OUT ADAPTER

ask.py, its decoder and its installer are byte for byte the files #7's stock run uses, so these answers pair with stock1's near and
near-think answers. Only the loader differs: #7's does not read Swift's weight names, so rank 4 is read by swift_adapter.py, the
loader the 240-question run used, and named as ask.py's installer names the weights. Both installers add B @ A in float32; the
scale is 1, as alpha equals the rank.
"""
import argparse
from pathlib import Path
import sys

import ask
import swift_adapter

SWIFT = {'wq_du': 'q_proj.linear', 'wk_dv': 'k_proj.linear', 'wv_dv': 'v_proj.linear', 'wo_ud': 'o_proj.linear'}


def load(folder, sites):
    if sorted(sites) != sorted(SWIFT.values()):
        raise ValueError('sites')
    return {(block, SWIFT[site]): pair for (block, site), pair in swift_adapter.load(folder, 4).items()}


if __name__ == '__main__':
    out, folder = sys.argv[1:]
    ask.SITES = list(SWIFT.values())
    ask.adapter.load = load
    ask.execute(argparse.Namespace(output=Path(out), arms=['near', 'near-think'], adapter=Path(folder), gate=False, masks=['111'],
                                   count=False))
