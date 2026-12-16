"""Verify all native choices and seek exact separating witnesses for validation failures."""

from hashlib import sha256
import json
from pathlib import Path
import sys
import zlib

import numpy as np
from scipy.optimize import linprog
from fiveway_report import PERM, ARMS, DENOMS, audit, rows, verify_cut
from desks import DESKS, TOKEN, key


ORDERS = np.array(PERM)


def barrier(gate, scores, y):
    # A wrong-token mixture whose least advantage is positive excludes the
    # correct token even if we choose the best possible direction for it.
    rivals = np.flatnonzero(np.arange(len(scores)) != y)
    advantage = scores[rivals] - scores[y]
    central = advantage @ (gate / gate.sum())
    for d in DENOMS:
        a = advantage + (d - 1) * central[:, None]
        if a.max(0).min() <= 0.0:
            continue
        k = len(rivals)
        margin = a.min(1)
        if margin.max() > 1.0e-8:
            support = np.eye(k)[margin.argmax()]
        else:
            lp = linprog(
                np.r_[np.zeros(k), -1.0],
                A_ub=np.column_stack([-a.T, np.ones(5)]),
                b_ub=np.zeros(5),
                A_eq=np.r_[np.ones(k), 0.0][None],
                b_eq=[1.0],
                bounds=[(0.0, 1.0)] * k + [(None, None)],
                method="highs",
            )
            assert lp.success
            support = lp.x[:-1]
            if (support @ a).min() <= 1.0e-8:
                continue
        proof = [
            d,
            gate.tolist(),
            scores[y].tolist(),
            [
                [float(w), scores[i].tolist()]
                for i, w in zip(rivals, support, strict=True)
                if w > 0.0
            ],
        ]
        assert verify_cut(proof) == d
        return proof
    return None


def trial(choices):
    viable = np.ones((3, 120), dtype=bool)
    native = True
    diff = 0
    witness = None
    for phase, y, old, alpha, z in choices:
        gate = np.array(alpha)
        values = np.array(z)
        assert gate.shape == (5,) and values.shape == (len(values), 5)
        assert 0 <= phase < 3 and 0 <= min(old, y) <= max(old, y) < len(values)
        assert (
            np.isfinite(values).all() and abs(sum(gate) - 1) < 1.0e-6 and min(gate) >= 0
        )
        # Stable first index on equality. The grammar orders legal IDs.
        best = (gate[ORDERS] @ values.T).argmax(1)
        viable[phase] &= best == y
        native &= y == old
        diff += int(best[0] != old)
        if best[0] == y:
            continue
        proof = barrier(gate, values, y)
        if proof and (witness is None or proof[0] < witness[0]):
            witness = proof
    encoded = [
        format(sum(int(v) << i for i, v in enumerate(a)), "030x") for a in viable
    ]
    return dict(
        n=len(choices),
        native=bool(native),
        diff=diff,
        projected=bool(viable[:, 0].all()),
        passes=encoded,
        cut=witness,
    )


def grade(label, source, tokenizer, work):
    from call_language import trace, Language
    from desk_serve import load
    from depth_capture import batches
    from tokenizers import Tokenizer

    log = audit(label)
    tasks = load(source)
    assert sha256(tokenizer.read_bytes()).hexdigest() == TOKEN
    lang = Language(Tokenizer.from_file(str(tokenizer)), tasks)
    domain = {key(x["case"]): d for d in DESKS for x in tasks[d]["val"]["catalog"]}
    order = sorted(domain)
    result = dict(domain=[domain[q] for q in order], order=order, arms={}, origin=[])
    for name in ARMS:
        start = next(
            i for i, r in enumerate(log) if r["event"] == "begin" and r["arm"] == name
        )
        stop = next(
            i for i, r in enumerate(log) if r["event"] == "finish" and r["arm"] == name
        )
        raw = (work / (name + ".private")).read_bytes()
        digest = sha256(raw).hexdigest()
        assert digest == log[stop]["digest"] and len(raw) == log[stop]["size"]
        result["origin"].append(digest)
        all_rows = json.loads(zlib.decompress(raw))
        assert sorted(all_rows) == order
        total = 0
        for group, x in zip(batches(tasks, name), log[start + 1 : stop], strict=True):
            assert key(group) == x["inputs"]
            assert (
                key({key(q["case"]): all_rows[key(q["case"])] for q in group})
                == x["rows"]
            )
            for q in group:
                h = key(q["case"])
                u = trace(lang, domain[h], q)
                actual = [
                    (stage[0] - 1, opts.index(y), len(opts))
                    for (stage, opts, _), y in zip(u, q["goal"], strict=True)
                    if len(opts) > 1
                ]
                assert actual == [
                    (phase, y, len(z)) for phase, y, old, alpha, z in all_rows[h]
                ]
                total += sum(r[-1] for r in actual)
        assert total == 4324
        result["arms"][name] = [trial(all_rows[q]) for q in order]
    assert len(list(rows(result))) == 4
    print(json.dumps(result, sort_keys=True, separators=(",", ":"), allow_nan=False))


if __name__ == "__main__":
    grade(sys.argv[1], *map(Path, sys.argv[2:]))
