"""Check the published span inequalities without loading activations or labels."""
import json
import struct
import sys
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parent / "receipts"
N, GOOD, MASS = 959, 748, 1 << 30


def check(ok, why):
    if not ok:
        raise ValueError(why)


def integer(x, low, high):
    check(type(x) is int and low <= x <= high, "integer outside domain")
    return x


def event(file, name, **fields):
    rows = map(json.loads, (ROOT / file).read_text().splitlines())
    row, = [r for r in rows if r.get("arm") == "forward" and r["event"] == name
            and all(r[k] == v for k, v in fields.items())]
    return row


def verify(r):
    integer(r["version"], 1, 1)
    integer(r["total"], N, N)
    head = event("tag01.jsonl", "prediction", tap="p3", lag=0)
    earlier = event("tag01.jsonl", "tune", tap=1, lag=0)["validation"]
    packet = (ROOT / "tag01_forward.tag").read_bytes()
    check(sha256(packet).hexdigest() == r["original_sha256"] == head["program"], "classifier")
    check(sha256(packet[:-32]).digest() == packet[-32:] and len(packet) == 9968, "packet")
    check(r["activation_sha256"] == event("words01.jsonl", "features")["sha"], "activations")
    acc = [integer(a, 0, N) for a in r["accuracy"]]
    exact = [integer(e, 0, 64) for e in r["exact"]]
    check(len(acc) == len(exact) == 3 and all(e <= a for e, a in zip(exact, acc)), "counts")
    check([exact[2], acc[2]] == head["validation"][:2] == [1, GOOD], "third pass")
    matched = integer(r["matched_h2"], 0, N - abs(acc[1] - GOOD))
    shift = integer(r["bias_shift"], 0, 149)
    bias = []
    for f in struct.unpack_from("<17f", packet, 8 + 17 * 4):
        num, den = f.as_integer_ratio()
        check((num << shift) % den == 0, "inexact bias scale")
        bias.append((num << shift) // den)
    seen = set()
    check(type(r["witnesses"]) is list, "witness list")
    for w in r["witnesses"]:
        index = integer(w["index"], 0, N - 1)
        check(index not in seen, "duplicate word")
        seen.add(index)
        target = integer(w["t"], 0, 16)
        counts = {}
        for j, count in w["mix"]:
            j = integer(j, 0, 16)
            check(j != target and j not in counts, "competitor")
            counts[j] = integer(count, 1, MASS)
        check(sum(counts.values()) == MASS, "mixture mass")
        A, B, C, D, E = w["gram"]
        check(all(type(x) is int for x in w["gram"]), "noninteger statistic")
        det = A*C - B*B
        proj = C*D*D - 2*B*D*E + A*E*E
        check(A > 0 and det > 0 and proj >= 0, "invalid Gram matrix")
        margin = sum(c*(bias[j] - bias[target]) for j, c in counts.items()) - (MASS << shift)//1024
        check(margin > 0 and margin**2 * det > 48**2 * proj, f"failed margin at word {index}")
    n = len(seen)
    lost = integer(r["held_losses"], max(0, n - (N - GOOD)), min(n, GOOD))
    print(f"""# Two earlier states and the frozen third-pass classifier

The checker verified {n} distinct exclusions among {N} validation words. Each competitor mixture wins by more than 1/1024 logit throughout the real span of the two earlier states within radius 48. At most {N-n} of {N} third-pass decisions can be reproduced.

The evaluator reports {lost} exclusions among {GOOD} originally correct words. This caps retention at {GOOD-lost}/{GOOD} and total accuracy at {N-lost}/{N}, even if every original error is corrected.

| Loss threshold | Reached |
| --- | --- |
| 8 losses rule out 99% retention | {"Yes" if lost >= 8 else "No"} |
| 38 losses exceed 5% | {"Yes" if lost >= 38 else "No"} |

| Input and classifier | Correct words of 959 | Exact documents of 64 |
| --- | --- | --- |
| First pass, frozen | {acc[0]} | {exact[0]} |
| Second pass, frozen | {acc[1]} | {exact[1]} |
| Third pass, frozen | {acc[2]} | {exact[2]} |
| Second pass, independently fitted | {earlier[1]} | {earlier[0]} |

The evaluator reports {matched}/{N} matching second- and third-pass decisions with the frozen classifier. The public checker verifies the integer inequalities and receipt digests. It relies on the evaluator for the captured statistics, target classes and label comparisons, including the count of originally correct exclusions. Uncertified words remain unresolved. These bounds apply only to this validation set and frozen classifier.""")


if __name__ == "__main__":
    verify(json.loads((Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "span01.json").read_text()))
