"""Observe the five inputs to Inkling's final depth attention without changing model outputs."""

from contextlib import contextmanager, nullcontext
import json
from pathlib import Path
import sys
from time import perf_counter
import zlib

import torch as t
from mask import Resident, attach, check, emit, runtime, sha
from common import raw
from call_language import Language, trace
from calls import orders
from desk_serve import INPUTS, load
from desks import DESKS, key
from pot_capture import WEIGHT
from programs import bind, unpack
from smallfit import ceiling
from tape import precompute


@contextmanager
def final_read(api, weights):
    mix = api.mix
    query = weights["model.final_input.query"]
    tape = []

    def inspect(states, q):
        actual = mix(states, q)
        if q is query:
            check(not tape and len(states) == 5 and len(actual) == 1, "one final read")
            terms = api.rms(t.stack(states, 1))
            scores = (terms @ q.reshape(-1, 2304).T) / 48
            gates = scores.transpose(1, 2).softmax(-1)
            full = t.bmm(gates, terms).squeeze(1)
            check(t.equal(full, actual[0]), "replay of native mix")
            tape.append(
                (terms, gates[:, 0], api.rms(full) * weights["model.norm.weight"])
            )
        return actual

    try:
        api.mix = inspect
        yield tape
    finally:
        api.mix = mix


def projections(states, norm, head, indices, mix):
    # Every row is a different candidate output. No full-vocabulary features leave the worker.
    vectors = head.index_select(0, indices).double() * norm.double()
    z = vectors @ states.double().T
    hidden = mix.double() @ states.double()
    rms = (hidden.square().mean() + 1.0e-6).sqrt()
    uncapped = (z @ mix.double()) / rms
    return z, 30 * (uncapped / 30).tanh()


def collect(s, lang, domain, items):
    import target_loss

    tree, y, count = target_loss.trace(items)
    weights = s.model.d
    with final_read(s.serve.api, weights) as tape:
        full, answers = precompute(s, items)
    check(len(tape) == 1 and t.equal(y, answers), "capture")
    states, mix, replay = tape[0]
    h = full[:, 0].contiguous()
    check(t.equal(replay[tree.ends], h), "unaltered hidden states")
    logits = s.model.logits(h)
    rows = {}
    j = 0
    error = 0.0
    for x in items:
        result = []
        for (stage, opts, _), target in zip(
            trace(lang, domain, x), x["goal"], strict=True
        ):
            if len(opts) > 1:
                node = tree.ends[j]
                coeff = mix[node]
                idx = t.tensor(opts)
                z, scores = projections(
                    states[node],
                    weights["model.norm.weight"],
                    weights["lm_head.weight"],
                    idx,
                    coeff,
                )
                obs = logits[j][idx]
                gap = float((obs.double() - scores).abs().max())
                error = max(error, gap)
                check(gap < 0.001, "projection")
                result.append(
                    [
                        stage[0] - 1,
                        opts.index(target),
                        int(obs.argmax()),
                        coeff.tolist(),
                        z.tolist(),
                    ]
                )
            j += 1
        rows[key(x["case"])] = result
    check(j == count == len(h), "positions")
    emit(
        event="slice",
        features=sha(raw(h)),
        target=sha(raw(answers)),
        positions=count,
        rows=key(rows),
        inputs=key(items),
        choices=sum(map(len, rows.values())),
        error=error,
    )
    return rows


def batches(data, source):
    if source == "catalog":
        yield from orders(data)[1]
        return
    view = "catalog" if source == "shared" else "near"
    for d in DESKS:
        part = data[d]["val"][view]
        for i in range(0, len(part), 3):
            yield part[i : i + 3]


@t.no_grad()
def run(path, adapter, out):
    start = perf_counter()
    runtime(
        "st15_depth", "64 validation paths only, retained facts, open fit vocabulary"
    )
    data = load(path)
    blob = adapter.read_bytes()
    check(sha(blob) == WEIGHT, "edit")
    s = Resident(attach())
    lang = Language(s.tok, data)
    lookup = {x["case"]: d for d in DESKS for x in data[d]["val"]["catalog"]}
    emit(event="input", inputs=INPUTS, edit=WEIGHT, schema=sha(lang.schema))
    for source in ("catalog", "shared", "near", "combined"):
        now = perf_counter()
        result = {}
        emit(event="begin", arm=source)
        need = source in ("shared", "combined")
        with (
            bind(s, "attention", unpack(blob, "attention", 3))
            if need
            else nullcontext()
        ):
            for x in batches(data, source):
                (d,) = {lookup[r["case"]] for r in x}
                result.update(collect(s, lang, d, x))
                check(perf_counter() - start < 75 * 60, "budget")
        check(len(result) == 64 and sum(map(len, result.values())) == 422, "coverage")
        payload = zlib.compress(
            json.dumps(
                result, sort_keys=True, separators=(",", ":"), allow_nan=False
            ).encode(),
            6,
        )
        check(len(payload) < 2**20, "record limit")
        with (out / (source + ".private")).open("xb") as f:
            f.write(payload)
        emit(
            event="finish",
            arm=source,
            digest=sha(payload),
            size=len(payload),
            seconds=perf_counter() - now,
        )
        s.verify(source, full=True)
    emit(event="complete", seconds=perf_counter() - start, peak_kib=ceiling())


if __name__ == "__main__":
    run(*[Path(q).resolve() for q in sys.argv[1:]])
