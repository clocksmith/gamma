"""No supervision here. Full and bounded rankings run on fresh prefills of each prompt."""

import os
from pathlib import Path
import resource
import sys
import time

import numpy as np
from tokenizers import Tokenizer
import torch

from panel import check_rows, lines, read
from common import check, clock, log, sha, write
from compare import compute, compare, schedule
from cpu import PIN, guard
from inkling import Reader, TOKENIZER, WIDTH, apply_readout, encode, features
from serve import offline_peer, snapshot


def measure_local(rows, out, stats):
    check(sha("readout.npy") == read("lenses.json")["readout.npy"], "projection hash")
    affine = np.load("readout.npy", allow_pickle=False)
    check(affine.shape == (3, WIDTH + 1) and np.isfinite(affine).all(), "C")
    w = read("model.json")["ask"]["D"]
    location = Path(os.environ["MODEL"])
    check(sha(location / "tokenizer.json") == TOKENIZER, "tokenizer")
    tok = Tokenizer.from_file(str(location / "tokenizer.json"))
    check(
        [tok.encode(a, add_special_tokens=False).ids for a in (" Yes", " No")] == [[155156], [150166]],
        "tokens",
    )
    counts = [len(encode(tok, r)[0]) for r in rows]
    print("preflight", len(rows), max(counts), flush=True)
    t = clock()
    reader = Reader(location)
    head = reader.d["lm_head.weight"][[155156, 150166]].float()
    stats.update(
        load_ns=clock() - t,
        model=PIN,
        tokenizer=TOKENIZER,
        readout=sha("readout.npy"),
        readout_bytes=affine.nbytes,
        check=sha("verified.json"),
    )

    def gap(hidden):
        values = 30 * torch.tanh((head @ hidden[-1]) / 30)
        check(torch.isfinite(values).all(), "nonfinite output")
        return float(values[0] - values[1])

    def local(row):
        before = clock()
        ids, digest = encode(tok, row)
        begin = clock()
        g = gap(reader.run(ids))
        complete = clock()
        c = apply_readout(affine, features(reader.taps))
        read_ns = clock() - complete
        first, second = reader.taps[:2]
        reader.taps = []
        retained = sum(t.untyped_storage().nbytes() for t in first)
        check(len({t.untyped_storage().data_ptr() for t in first}) == 4, "storages alias")
        return (
            dict(
                id=row["id"],
                tokens=len(ids),
                prompt_sha=digest,
                gap=g,
                C=c,
                C_ns=read_ns,
                tap_bytes=retained,
                render_ns=begin - before,
            ),
            first,
            second,
        )

    def coda(tap):
        return gap(reader.coda(tap))

    def parity(row):
        ids, _ = encode(tok, row)
        ref = reader.run(ids)
        check(torch.equal(ref, reader.coda(reader.taps[2])), "third Coda")
        reader.taps = []
        # Use Model.block directly for an independent uninstrumented forward.
        from cpu import Model

        reader.block = Model.block.__get__(reader, Reader)
        try:
            check(torch.equal(ref, reader.hidden(ids)), "untapped forward")
        finally:
            del reader.block

    before = clock()
    parity(rows[0])
    start = clock()
    stats.update(before_ns=start - before, rss_start=snapshot(os.getpid()))
    path = out / "batches.jsonl"
    for i in range(24):
        group = rows[i * 20 : i * 20 + 20]
        results = []
        for name in schedule(i):
            result = compute(group, name, w, local, coda)
            result.update(high_water=snapshot(os.getpid()))
            results.append(result)
            log(path, dict(index=i, result=result))
            print(
                "complete",
                i + 1,
                name,
                len(result["first"]),
                "elapsed",
                round((clock() - start) / 1e9, 3),
                flush=True,
            )
        compare(*results, w)
        del result, results
    finished = clock()
    parity(rows[-1])
    stats.update(after_ns=clock() - finished, service_ns=finished - start, batches=sha(path))


def measure_peer(rows, out, stats):
    qwen = Path(os.environ["QWEN"])
    path = out / "calls.jsonl"
    with offline_peer(out, qwen, stats) as (pid, ask):
        start = clock()
        peak = snapshot(pid)
        for i, r in enumerate(rows):
            t = clock()
            reply = ask(r)
            reply["wall_ns"] = clock() - t
            log(path, reply)
            peak = max(peak, snapshot(pid))
            if (i + 1) % 10 == 0:
                print("complete", i + 1, "elapsed", round((clock() - start) / 1e9, 3), flush=True)
        stats.update(service_ns=clock() - start, helper_peak_bytes=peak)
    before = clock()
    check(sha(qwen) == stats["weights"], "checkpoint changed")
    stats.update(recheck_ns=clock() - before, replies=sha(path), selection=sha("choices.json"))


@torch.inference_mode()
def run(phase):
    start = clock()
    guard(60)
    check(phase in ("local", "peer") and __debug__ and torch.get_num_threads() == 6, "configuration")
    check(sha("requests.jsonl") == read("CASES.json")["requests.jsonl"], "cases")
    rows = check_rows(lines("requests.jsonl"))
    out = Path(phase).resolve()
    out.mkdir(mode=0o700)
    stats = dict(
        phase=phase,
        source=sha("requests.jsonl"),
        parameters=sha("model.json"),
        expert=sha("expert.so"),
        pins=sha("WORKER.sha256"),
        torch=torch.__version__,
        numpy=np.__version__,
        python=sys.version.split()[0],
    )
    if phase == "local":
        measure_local(rows, out, stats)
    else:
        measure_peer(rows, out, stats)
    stats.update(
        elapsed_ns=clock() - start,
        cpu_seconds=time.process_time(),
        peak_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
    )
    write(out / "receipt.json", stats)


if __name__ == "__main__":
    run(sys.argv[1])
