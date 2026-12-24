"""Rule 8 of device_answers.py: are the tapes in two files the same bit for bit? usage: bits.py ONE.pt OTHER.pt"""
import sys

import torch


def apart(one, two, at=''):
    """The places where two nested tapes differ."""
    if isinstance(one, dict):
        return ([at + ' keys'] if set(one) != set(two) else []) + [x for k in one if k in two for x in apart(one[k], two[k], f'{at}/{k}')]
    if isinstance(one, (list, tuple)):
        return [at + ' length'] if len(one) != len(two) else [x for k, (a, b) in enumerate(zip(one, two)) for x in apart(a, b, f'{at}/{k}')]
    same = one.dtype == two.dtype and torch.equal(one, two) if torch.is_tensor(one) else one == two
    return [] if same else [at + (f' by at most {float((one.double() - two.double()).abs().max())}' if torch.is_tensor(one) and one.shape == two.shape else '')]


if __name__ == '__main__':
    one, two = (torch.load(f, map_location='cpu') for f in sys.argv[1:])
    found = apart(one, two)
    print({k: len(v) for k, v in one.items()}, 'texts by lanes;', 'the same bit for bit' if not found else f'{len(found)} places differ: {found[:12]}', flush=True)
    raise SystemExit(bool(found))
