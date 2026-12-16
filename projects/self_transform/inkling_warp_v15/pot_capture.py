"""Get legal next logits for three policies from the exact validation paths."""

import json
import sys
from contextlib import nullcontext
from pathlib import Path
from time import perf_counter

import torch as t
from call_head import bucket, objective
from call_language import Language, trace
from common import raw
from desk_serve import INPUTS, load
from desks import DESKS, key
from mask import Resident, attach, check, emit, runtime, sha
from programs import bind, unpack
from smallfit import ceiling
from tape import precompute

WEIGHT = "e48ab1b8d12c6d747644170aa8424653b5ebfc74372774e9aac2946e97b04aac"


def capture(run, lang, d, group):
    hidden, target = precompute(run, group)
    hs = hidden[:, 0].contiguous()
    b = bucket(lang, d, group, hs, target)
    head = run.model.d["lm_head.weight"]
    objective(b, None, head, 1, run.model.logits)
    x, _, ids, gold, _ = b
    scores = 30 * t.tanh((head[ids.clamp_min(0)].float() * x[:, None]).sum(-1) / 30.0)
    rows = {}
    n = 0
    for q in group:
        arr = []
        for _, opts, _ in trace(lang, d, q):
            if len(opts) == 1:
                continue
            check(ids[n, : len(opts)].tolist() == opts, "choice order")
            arr.append(scores[n, : len(opts)].tolist())
            n += 1
        rows[q["case"]] = arr
    check(n == len(gold), "all eligible tokens")
    emit(
        event="batch",
        size=len(rows),
        features=sha(raw(hs)),
        inputs=key(group),
        target=sha(raw(target)),
        scores=key(rows),
        choices=n,
        tokens=sum(len(q["ids"]) for q in group),
        positions=len(hs),
    )
    return rows


def run(f, packet, out):
    start = perf_counter()
    runtime("st15_potential", "open fit vocabulary, 64 validation histories, retain")
    src = load(f)
    b = packet.read_bytes()
    check(sha(b) == WEIGHT, "attention")
    s = Resident(attach())
    lang = Language(s.tok, src)
    emit(event="input", source=INPUTS, weights=WEIGHT, schema=sha(lang.schema))
    for name, prompt in [("near", "near"), ("shared", "catalog"), ("combined", "near")]:
        before = perf_counter()
        rows = {}
        emit(event="begin", arm=name)
        with nullcontext() if name == "near" else bind(s, "attention", unpack(b, "attention", 3)):
            for d in DESKS:
                items = src[d]["val"][prompt]
                for i in range(0, len(items), 3):
                    rows.update(capture(s, lang, d, items[i : i + 3]))
                    check(perf_counter() - start < 80 * 60, "time")
        check(len(rows) == 64 and sum(map(len, rows.values())) == 422, "coverage")
        body = json.dumps(rows, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
        check(len(body) < 1024**2, "size")
        (out / (name + ".private")).write_bytes(body)
        emit(
            event="finish", arm=name, digest=sha(body), bytes=len(body), seconds=perf_counter() - before
        )
        s.verify(name, full=True)
    emit(event="complete", seconds=perf_counter() - start, peak_kib=ceiling())


if __name__ == "__main__":
    run(*[Path(x).resolve() for x in sys.argv[1:]])
