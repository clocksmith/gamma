"""Accounting for physical A/B runs and model calls attributable to the fixed policies."""

from collections import Counter
from hashlib import sha256
from pathlib import Path
from statistics import median
import sys

from panel import lines, read, check_rows
from common import instruction, check, sha, write
from route_pair import batches, subset, ARMS, ORIGINAL

HERE = Path(__file__).resolve().parent


def input_digest(folder, phase):
    files = ["requests.jsonl"] + (["choices.json"] if phase == "peer" else [])
    manifest = "".join(sha(folder / key) + "  " + key + "\n" for key in files)
    return sha256(manifest.encode()).hexdigest()


def binding(folder, phase):
    log = read(folder / phase / "ledger.json")
    meta = read(folder / phase / "receipt.json")
    check(log["receipt"] == sha(folder / phase / "receipt.json"), "receipt")
    check(
        log["total_ns"] == log["build_ns"] + log["verify_ns"] + log["process_ns"]
        and log["process_ns"] >= meta["elapsed_ns"] >= meta["service_ns"] > 0,
        "clock",
    )
    check(
        log["inputs"] == input_digest(folder, phase)
        and meta["source"]
        == sha(folder / "requests.jsonl")
        == read(HERE / "CASES.json")["requests.jsonl"],
        "source data",
    )
    check(
        meta["phase"] == phase
        and meta["parameters"] == sha(ORIGINAL / "model.json")
        and meta["pins"] == sha(HERE / "WORKER.sha256"),
        "worker",
    )
    ref = read(ORIGINAL / "test/local/receipt.json")
    check(all(meta[k] == ref[k] for k in ("expert", "torch", "numpy")), "runtime")
    if phase == "local":
        check(
            meta["batches"] == sha(folder / "local/batches.jsonl")
            and meta["check"] == sha(folder / "verified.json") == sha(ORIGINAL / "test/verified.json"),
            "local receipt",
        )
        check(
            all(meta[k] == ref[k] for k in ("model", "tokenizer"))
            and meta["readout"] == ref["fit"]["readout.npy"],
            "Inkling",
        )
    else:
        peer = read(ORIGINAL / "test/peer/receipt.json")
        check(
            meta["selection"] == sha(folder / "choices.json")
            and meta["replies"] == sha(folder / "peer/calls.jsonl")
            and meta["peer_exit"] == 0,
            "peer receipt",
        )
        check(
            all(meta[k] == peer[k] for k in ("weights", "libraries", "program", "argv", "tokens")),
            "Qwen",
        )
    return log["total_ns"], meta


def speed(pairs):
    check(len(pairs) == 24, "pairs")
    totals = {}
    for k, name in enumerate(("full", "skip")):
        groups = [pair[k] for pair in pairs]
        totals[name] = {
            field: sum(b[field] for b in groups)
            for field in ("batch_ns", "local_ns", "first_ns", "second_ns")
        }
        r = totals[name]
        r.update(
            branch_ns=r["batch_ns"] - r["local_ns"],
            extra_reads=sum(20 + len(x["first"]) for x in groups),
            retained_bytes=max(x["retained_bytes"] for x in groups),
            batch_median_ns=median(x["batch_ns"] for x in groups),
            by_order_ns=[sum(x["batch_ns"] for x in groups[i::2]) for i in (0, 1)],
        )
    a, b = totals["full"], totals["skip"]
    wins = [x - y for x, y in zip(a["by_order_ns"], b["by_order_ns"], strict=True)]
    return dict(
        **totals,
        saved_by_order_ns=wins,
        skipped_per_batch=[20 - len(s["first"]) for _, s in pairs],
        faster_batches=sum(f["batch_ns"] > s["batch_ns"] for f, s in pairs),
        shortcut=(10 * b["branch_ns"] <= 9 * a["branch_ns"] and min(wins) > 0),
    )


def local_ledger(folder):
    duration, meta = binding(folder, "local")
    rows = check_rows(lines(folder / "requests.jsonl"))
    expected = {r["id"]: r for r in rows}
    pairs = list(batches(folder, subset()))
    for full, small in pairs:
        for r in full["rows"]:
            text = (
                "<|message_system|><|content_text|>Thinking effort level: 0<|end_message|>"
                "<|message_user|><|content_text|>"
                + instruction(expected[r["id"]])
                + "<|end_message|><|message_model|><|content_text|>Answer:"
            )
            check(
                sha256(text.encode()).hexdigest() == r["prompt_sha"] and 0 < r["tokens"] <= 128,
                "local context",
            )
    summary = speed(pairs)
    check(
        summary["full"]["batch_ns"] + summary["skip"]["batch_ns"] <= meta["service_ns"], "service clock"
    )
    summary.update(
        physical_ns=duration,
        peak_bytes=meta["peak_bytes"],
        tokens_per_path=sum(r["tokens"] for a, b in pairs for r in a["rows"]),
    )
    return summary


def costs(folder):
    local = local_ledger(folder)
    duration, peer = binding(folder, "peer")
    terms = read(folder / "choices.json")
    replies = lines(folder / "peer/calls.jsonl")
    observed = []
    for full, _ in batches(folder, subset()):
        observed.extend(full["rows"])
    requests = lines(folder / "requests.jsonl")
    for a, b, c, d in zip(requests, observed, terms, replies, strict=True):
        check(a["id"] == b["id"] == c["id"] == d["id"], "sequence")
        q = (
            "<|im_start|>user\n"
            + instruction(a)
            + "<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\nAnswer:"
        ).encode()
        check(
            sha256(q).hexdigest() == d["prompt_sha"]
            and d["bytes"] == len(q)
            and d["timing"]["prompt_n"] == d["tokens"] > 0
            and d["timing"].get("cache_n", 0) == 0
            and d["wall_ns"] >= d["socket_ns"] > 0,
            "peer context",
        )
    check(sum(r["wall_ns"] for r in replies) <= peer["service_ns"], "all peer calls")
    by_method = {}
    for m in (*ARMS, "local", "calibrated", "peer", "canonical", "canonical_A"):
        bill = Counter()
        for r, plan, step in zip(observed, terms, replies, strict=True):
            scale = (2 if r["id"].endswith("+") else 0) if m.startswith("canonical") else 1
            use = "A" if m == "canonical_A" else m
            if m != "peer":
                bill.update(
                    local_calls=scale,
                    local_tokens=r["tokens"] * scale,
                    measured_local_ns=scale * (r["local_ns"] - (0 if m in ("FC", "FD") else r["C_ns"])),
                )
            if m == "peer" or plan["selected"].get(use):
                bill.update(
                    calls=scale,
                    helper_ns=step["wall_ns"] * scale,
                    helper_tokens=step["tokens"] * scale,
                    helper_bytes=step["bytes"] * scale,
                )
        check(
            bill["calls"]
            == (480 if m == "peer" else 0 if m in ("local", "calibrated", "canonical") else 120),
            "charges",
        )
        if m == "FD":
            bill.update(
                full_with_helper_ns=local["full"]["batch_ns"] + bill["helper_ns"],
                skip_with_helper_ns=local["skip"]["batch_ns"] + bill["helper_ns"],
            )
        else:
            bill["component_ns"] = bill["measured_local_ns"] + bill["helper_ns"]
        by_method[m] = dict(bill)
    return dict(
        local=local,
        peer_ns=duration,
        peer_peak_bytes=peer["helper_peak_bytes"],
        total_worker_ns=local["physical_ns"] + duration,
        usage=by_method,
    )


if __name__ == "__main__":
    folder = HERE / "evidence"
    if sys.argv[1:] == ["local"]:
        print(local_ledger(folder))
    elif sys.argv[1:] == ["--save"]:
        write(folder / "costs.json", costs(folder))
    else:
        check(costs(folder) == read(folder / "costs.json"), "costs")
