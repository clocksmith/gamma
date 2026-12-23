"""#3 cut the ordinary way: the same rank in every matrix. compact.py's coder and format, without its choice of directions.

usage: even.py ADAPTER_FOLDER OUT_FOLDER
One rank over #3's 120 matrices holds 482,304 numbers, so a file no larger than k512b4's 524,160 bytes has room for rank times bits
equal to 8 and no more. That leaves four shapes, and all four are written, with one more that is 4% larger than k512b4: rank 3 at 3
bits. No question is used.
"""
from pathlib import Path
import sys
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[1]), str(HERE.parents[1]/'char')]
import compact  # noqa: E402

SIZE = 524_160  # k512b4's
SHAPES = {'r2b4': (2, 4), 'r3b3': (3, 3), 'r1b8': (1, 8), 'r4b2': (4, 2), 'r8b1': (8, 1)}  # name: (rank, bits)


def cut(pairs, rank, bits, limit=SIZE * 21 // 20):
    """The file, and the share of the squared change it leaves out. compact.pack asks `choose` how many directions each matrix keeps."""
    if any(min(b.shape[1], a.shape[0]) < rank for a, b in pairs.values()):
        raise ValueError('rank')
    with patch.object(compact, 'choose', lambda strength, *_: dict.fromkeys(strength, rank)):
        blob, missed = compact.pack(pairs, limit, bits)
    if len(blob) > limit:
        raise ValueError('too large for this comparison')
    return blob, missed


if __name__ == '__main__':
    import adapter
    loaded = adapter.load(Path(sys.argv[1]), compact.SITES[:-1])
    for name, (rank, bits) in SHAPES.items():
        blob, missed = cut(loaded, rank, bits)
        with (Path(sys.argv[2])/f'{name}.stlr').open('xb') as file:
            file.write(blob)
        edit = compact.unpack(blob)
        print(dict(file=name, bytes=len(blob), bits=bits, matrices=len(edit), directions=sum(len(v[0]) for v in edit.values()),
                   change_left_out=round(missed, 4), sha=compact.sha256(blob).hexdigest()))
