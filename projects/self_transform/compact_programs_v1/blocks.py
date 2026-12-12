"""Portable receipt. No original sentences, document order within blocks, or full corpus."""

import json
import numpy as np
from pathlib import Path


def blocks():
    out = {}
    for lang, rows in json.loads(Path("blind/cases.json").read_text()).items():
        a = []
        for k in range(0, len(rows), 12):
            group = rows[k : k + 12]
            x = np.concatenate([r["x"] for r in group])
            y = np.concatenate([r["y"] for r in group])
            h = np.bincount(x * 27 + y, minlength=729 * 27)
            assert h.max() < 65536
            a.append(h.reshape(729, 27))
        out[lang] = np.asarray(a, dtype="<u2")
    return out


if __name__ == "__main__":
    np.savez_compressed("scores/blocks.npz", **blocks())
