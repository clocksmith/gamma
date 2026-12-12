import hashlib
import re
import unicodedata
from pathlib import Path
import numpy as np

ABC = " abcdefghijklmnopqrstuvwxyz"
LANGS = ["en", "de", "es"]


def load(split, seen):
    for line in Path("corpus/" + split).read_text().splitlines():
        if not line.startswith("# text = "):
            continue
        s = unicodedata.normalize("NFKD", line[9:].casefold())
        s = re.sub(
            "[^a-z]+", " ", "".join(c for c in s if not unicodedata.combining(c))
        ).strip()
        if len(s) < 40:
            continue
        key = hashlib.sha256(s.encode()).hexdigest()
        if key in seen:
            continue
        seen.add(key)
        a = np.array([ABC.index(c) for c in " " + s + " "])
        yield (a[:-2] * 27 + a[1:-1]) * 27 + a[2:]


def counts(ids):
    return np.bincount(ids, minlength=27**3).reshape(-1, 27)


def prepare():
    out = {}
    seen = set()
    for lang in LANGS:
        tr = np.concatenate(list(load(lang + "-train", seen)))
        val = np.concatenate(list(load(lang + "-dev", seen)))
        print(lang, len(tr), len(val))
        assert len(tr) >= 300000 and len(val) >= 24576
        out[lang + "_base"] = counts(tr[:200000])
        out[lang + "_support"] = counts(tr[200000:300000])
        out[lang + "_val"] = counts(val[:24576])
    mix = sum(out[l + "_base"] for l in LANGS)
    logp = np.log((mix + 0.5) / (mix.sum(1, keepdims=True) + 13.5))
    z = np.rint(logp * 256)
    assert abs(z).max() <= 4096
    out["base"] = z.astype("<i2")
    np.savez("development.npz", **out)
    Path("exclusions.tmp").write_text("".join(k + "\n" for k in sorted(seen)))
    Path("exclusions.tmp").replace("excluded.txt")


if __name__ == "__main__":
    prepare()
