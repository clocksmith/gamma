"""Rebuild the validation statistics from the pinned forward capture, without a model."""
import contextlib
import io
import json
import math
import operator
import struct
import sys
from hashlib import sha256
from pathlib import Path

from span_report import N, ROOT, check, verify

TAGS = "ADJ ADP ADV AUX CCONJ DET INTJ NOUN NUM PART PRON PROPN PUNCT SCONJ SYM VERB X".split()
ROW = struct.Struct("<2304f")


def labels(root):
    manifest = (ROOT.parent / "words/SHA256SUMS").read_text().splitlines()
    hashes = {name: h for h, name in map(str.split, manifest)}
    def read(name):
        data = (root / "words" / name).read_bytes()
        check(sha256(data).hexdigest() == hashes[name], name)
        return json.loads(data)
    prompts, keys = read("validation-prompts.json"), read("validation-keys.json")
    check(len(prompts) == len(keys) == 64 and {p["id"] for p in prompts} == keys.keys(), "ids")
    docs = [[TAGS.index(t) for t in keys[p["id"]]] for p in prompts]
    check(all(len(p["words"]) == len(d) for p, d in zip(prompts, docs)), "lengths")
    check(sum(map(len, docs)) == N, "validation words")
    return docs


def lift(x, shift):
    n, d = x.as_integer_ratio()
    check((n << shift) % d == 0, "inexact scaling")
    return (n << shift) // d


def decode(packet, shift):
    check(packet[:8] == b"POS1\0\2\0\1", "forward third-pass header")
    values = struct.unpack_from("<34f", packet, 8)
    codes = [(b >> i) & 3 for b in packet[144:-32] for i in (0, 2, 4, 6)]
    rows = []
    for j, s in enumerate(values[:17]):
        # Round the odd multiple to binary32 before converting it to an integer.
        table = [lift(struct.unpack("<f", struct.pack("<f", q*s))[0], shift) for q in (-3,-1,1,3)]
        rows.append([table[c] for c in codes[j*2304:(j+1)*2304]])
    return rows, [lift(b, shift) for b in values[17:]]


def dot(a, b):
    return sum(map(operator.mul, a, b))


def project(row, weights, bias):
    shift = max(0, 24 - math.frexp(min(abs(x) for x in row if x))[1])
    x = [lift(v, shift) for v in row]
    norm2 = dot(x, x)
    check(norm2 * 10**16 > 1 << (2*shift), "normalization floor")
    scores = [dot(x, w) for w in weights]
    best = 0
    for j in range(1, len(scores)):
        # Compare a > -b * sqrt(norm2) via the increasing map t -> t * abs(t).
        a, b = 48*(scores[j] - scores[best]), bias[j] - bias[best]
        if a*abs(a) > -b*abs(b)*norm2:
            best = j
    return best, x, scores


def replay(root, r):
    with contextlib.redirect_stdout(io.StringIO()):
        verify(r)
    docs = labels(root)
    truth = sum(docs, [])
    weights, bias = decode((ROOT / "tag01_forward.tag").read_bytes(), r["bias_shift"])
    witnesses = {w["index"]: w for w in r["witnesses"]}
    cache, preds = {}, []
    with (root / "words01/forward.f32").open("rb") as f:
        h = sha256()
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
        check(f.tell() == 4*5996*ROW.size and h.hexdigest() == r["activation_sha256"], "capture")
        for p in range(3):
            f.seek((p*5996 + 3855)*ROW.size)
            preds.append([])
            for i in range(N):
                t, x, scores = project(ROW.unpack(f.read(ROW.size)), weights, bias)
                preds[p].append(t)
                if i not in witnesses:
                    continue
                w = witnesses[i]
                v = sum(c*(scores[j] - scores[w["t"]]) for j, c in w["mix"])
                if p == 0:
                    cache[i] = x, v
                elif p == 1:
                    y, u = cache.pop(i)
                    check([dot(y,y), dot(y,x), dot(x,x), u, v] == w["gram"], f"Gram at {i}")
                else:
                    check(t == w["t"], f"target at {i}")
    for p, pred in enumerate(preds):
        check(sum(a == b for a,b in zip(pred, truth)) == r["accuracy"][p], "accuracy")
        ids = iter(pred)
        check(sum([next(ids) for _ in d] == d for d in docs) == r["exact"][p], "exact")
    check(sum(a == b for a,b in zip(*preds[1:])) == r["matched_h2"], "agreement")
    check(sum(preds[2][i] == truth[i] for i in witnesses) == r["held_losses"], "losses")
    print(f"Verified all {len(witnesses)} witnesses and validation counts across {N} words.")


if __name__ == "__main__":
    path = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "span01.json"
    replay(Path(sys.argv[1]), json.loads(path.read_bytes()))
