"""Score frozen and batch-adapted vocabularies against materialized random-access archives."""

import argparse
import hashlib
import json
import os
import platform
import sys
import resource
import time
from collections import Counter, defaultdict
from pathlib import Path

import archive
import method

ROOT = Path(__file__).resolve().parent
CONTRACT = json.loads((ROOT / "evaluation.json").read_text())
FREEZE = "SHA256SUMS-DELIVERY-FREEZE"
CORE = ("archive.py", "score.py", "test_archive.py", "evaluation.json", "method.py", "parse.c",
        "panel/manifest.json", "panel/select_panel.py", "panel/sources.json", "rewrite_eval.py",
        "rewrites/variants.cjs", "rewrites/package.json", "rewrites/package-lock.json", "rewrites/PROTOCOL.md")


def dump(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + ".tmp")
    temp.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n")
    os.replace(temp, path)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def freeze(root, extras):
    paths = sorted(set(CORE) | set(extras))
    output = "".join(f"{digest(root / p)}  {p}\n" for p in paths)
    path = root / FREEZE
    if path.exists() and path.read_text() != output:
        raise ValueError("a different freeze already exists")
    path.write_text(output)


def confirm(root):
    lines = (root / FREEZE).read_text().splitlines()
    frozen = dict(line.split("  ", 1)[::-1] for line in lines)
    if not set(CORE).issubset(frozen):
        raise ValueError("incomplete freeze")
    for file, expected in frozen.items():
        if digest(root / file) != expected:
            raise ValueError(f"changed frozen file: {file}")


def validate_manifest(panel):
    train = set(panel["splits"]["train"])
    records = panel["files"]
    if len(train) != CONTRACT["training_files"] or len(panel["splits"]["train"]) != len(train):
        raise ValueError("training size")
    training_repos = {records[h]["repository"] for h in train}
    known, unseen = set(), set()
    for split, files in panel["splits"].items():
        if split == "train":
            continue
        ids = set(files)
        if len(ids) != CONTRACT["batch_files"] or len(ids) != len(files):
            raise ValueError(f"batch size or duplicates: {split}")
        if split.startswith("known"):
            if not ids <= train or known & ids:
                raise ValueError(f"known overlap: {split}")
            known |= ids
        elif split.startswith("unseen"):
            if ids & (train | unseen) or training_repos & {records[h]["repository"] for h in ids}:
                raise ValueError(f"unseen contamination: {split}")
            unseen |= ids
        else:
            raise ValueError(f"unexpected split: {split}")
    if not known or not unseen:
        raise ValueError("missing either regime")


def raw_batch(panel, split, cache):
    names, data, repos = [], [], []
    for h in panel["splits"][split]:
        item = panel["files"][h]
        raw = (cache / h).read_bytes()
        if hashlib.sha256(raw).hexdigest() != h or len(raw) != item["bytes"]:
            raise ValueError(f"corrupt panel file {h}")
        names.append(f'{item["package"]}/{item["path"]}')
        data.append(raw)
        repos.append(item["repository"])
    if len(set(names)) != len(names):
        raise ValueError("duplicate file path")
    return names, data, repos


def export_plan(plan):
    return {"ids": list(plan.ids), "native": plan.native, "priority": list(plan.priority),
            "objective": plan.objective, "metrics": plan.metrics}


def fit(data, vocab, cap, output_pools):
    start = time.perf_counter()
    plans = method.fit(data, vocab, cap)
    expected = sorted(CONTRACT["ordinary_arms"] + CONTRACT["treatment_arms"])
    if sorted(plans) != expected:
        raise ValueError(f"arms {list(plans)} differ from contract {expected}")
    for name, p in plans.items():
        if len(p.ids) + 1 > cap or len(set(p.ids)) != len(p.ids):
            raise ValueError(f"plan violates cap: {name}")
    output_pools[str(cap)] = {arm: export_plan(plan) for arm, plan in plans.items()}
    return plans, time.perf_counter() - start


def observed_scores(names, raw, repos, vocab, plans):
    cache, rows = {}, {}
    for arm, plan in plans.items():
        if plan not in cache:
            start = time.perf_counter()
            parses = method.encode(raw, vocab, plan)
            parse_s = time.perf_counter() - start
            start = time.perf_counter()
            row = archive.score(names, raw, vocab.entries, plan.ids, parses)
            repo_rows = defaultdict(Counter)
            for repo, tok, frame, content in zip(repos, row.pop("per_file_tokens"), row.pop("frames_bytes"), raw):
                repo_rows[repo].update(files=1, tokens=tok, frame_bytes=frame, raw_bytes=len(content))
            cache[plan] = dict(row, by_repository=dict(repo_rows), parse_s=parse_s,
                               serialize_and_verify_s=time.perf_counter() - start)
        rows[arm] = {**cache[plan], "fit_metrics": plan.metrics}
    return rows


def baseline_frames(names, raw, repos):
    rows = {}
    for level in (3, 19):
        start = time.perf_counter()
        row = archive.zstd_score(names, raw, level)
        by_repo = defaultdict(Counter)
        for repo, frame in zip(repos, row.pop("frames_bytes")):
            by_repo[repo].update(files=1, frame_bytes=frame)
        rows[f"zstd_{level}"] = dict(row, by_repository=dict(by_repo), wall_s=time.perf_counter() - start)
    return rows


def summarize(rows, zstd):
    out = []
    for stage in ("frozen", "adapted"):
        for source in ("known", "unseen"):
            for cap in CONTRACT["budgets_total_entries_including_escape"]:
                selected = [r for r in rows if r["stage"] == stage and r["split"].startswith(source) and r["cap"] == cap]
                if not selected:
                    continue
                sums = defaultdict(Counter)
                repos = defaultdict(Counter)
                for r in selected:
                    for arm, measures in r["arms"].items():
                        sums[arm].update({k: measures[k] for k in ("tokens", "installed_bytes", "standalone_bytes",
                                                                  "escaped_bytes", "raw_bytes")})
                        for repo, measurements in measures["by_repository"].items():
                            repos[repo][arm] += measurements["tokens"]
                    for arm, measures in zstd[r["split"]].items():
                        sums[arm].update(installed_bytes=measures["archive_bytes"],
                                         standalone_bytes=measures["archive_bytes"])
                delta = {repo: d["sixbit_tokens"] - d["ordinary_tokens"] for repo, d in sorted(repos.items())}
                vs = {arm: sums["sixbit_tokens"]["tokens"] - sums[arm]["tokens"]
                      for arm in ("ordinary_tokens", "bpe_exact", "bpe_native")}
                n, wins = len(delta), sum(x < 0 for x in delta.values())
                total_delta = sum(delta.values())
                if total_delta != vs["ordinary_tokens"]:
                    raise AssertionError("cluster sum differs from pooled comparison")
                other = ["ordinary_bytes", "bpe_exact", "bpe_native", "zstd_3", "zstd_19"]
                out.append(dict(stage=stage, source=source, cap=cap, batches=len(selected), repository_count=n,
                                sums=sums, delta_tokens_vs_ordinary_by_repository=delta,
                                leave_one_out_delta_tokens={repo: total_delta - d for repo, d in delta.items()},
                                delta_tokens_vs_controls=vs, repository_wins= wins,
                                repository_ties=sum(x == 0 for x in delta.values()),
                                strict_panel_token_gate=all(x < 0 for x in vs.values()) and 2*wins > n,
                                strict_archive_gate={
                                    k: all(sums["sixbit_bytes"][k] < sums[a][k] for a in other)
                                    for k in ("installed_bytes", "standalone_bytes")}))
    return out


def rewrite_pass(out, panel, objects):
    import rewrite_eval
    evidence = json.loads((out / "models.json").read_text())
    if evidence["freeze_sha256"] != digest(ROOT / FREEZE):
        raise ValueError("rewrite requested against a different model freeze")
    vocab = method.Vocabulary(tuple(bytes.fromhex(h) for h in evidence["entries"]),
                              tuple(tuple(bytes.fromhex(h) for h in pair) for pair in evidence["merges"]))
    p = evidence["plans"]["64"]["ordinary_tokens"]
    plan = method.Plan(tuple(p["ids"]), p["native"], tuple(p["priority"]), p["objective"])
    results = {}
    for split in sorted(set(panel["splits"]) - {"train"}):
        names, raw, _ = raw_batch(panel, split, objects)
        results[split] = rewrite_eval.run(names, raw, vocab, plan, 64)
        dump(out / "rewrite.json", results)
        print(f"rewrite {split} completed", flush=True)


def execute(args):
    confirm(ROOT)
    out = args.out
    panel = json.loads((ROOT / "panel/manifest.json").read_text())
    validate_manifest(panel)
    if args.rewrite_only:
        rewrite_pass(out, panel, args.objects)
        return
    caps = CONTRACT["budgets_total_entries_including_escape"]
    splits = sorted(k for k in panel["splits"] if k != "train")
    started = time.time()
    _, train_data, _ = raw_batch(panel, "train", args.objects)
    tick = time.perf_counter()
    vocab = method.train(train_data)
    train_s = time.perf_counter() - tick
    model = dict(entries=[b.hex() for b in vocab.entries], merges=[[a.hex(), b.hex()] for a, b in vocab.merges],
                 training_split="train", training_sha256=hashlib.sha256("".join(panel["splits"]["train"]).encode()).hexdigest(),
                 freeze_sha256=digest(ROOT / FREEZE), plans={}, training_s=train_s, fits_s={})
    frozen = {}
    for cap in caps:
        frozen[cap], model["fits_s"][str(cap)] = fit(train_data, vocab, cap, model["plans"])
        print(f"frozen fit {cap} completed", flush=True)
    dump(out / "models.json", model)
    zstd, rows, learned = {}, [], {"freeze_sha256": digest(ROOT / FREEZE), "batches": {}}
    for stage in ("frozen", "adapted"):
        for split in splits:
            names, raw, repos = raw_batch(panel, split, args.objects)
            if stage == "frozen":
                zstd[split] = baseline_frames(names, raw, repos)
            else:
                learned["batches"][split] = {}
            for cap in caps:
                fit_s = 0.0
                plans = frozen[cap]
                if stage == "adapted":
                    plans, fit_s = fit(raw, vocab, cap, learned["batches"][split])
                rows.append(dict(stage=stage, split=split, cap=cap, joint_fit_s=fit_s,
                                 arms=observed_scores(names, raw, repos, vocab, plans)))
                dump(out / "observations.json", rows)
                print(f"{stage} {split} {cap} completed", flush=True)
        if stage == "frozen":
            dump(out / "zstd.json", zstd)
    dump(out / "adapted-plans.json", learned)
    summary = summarize(rows, zstd)
    dump(out / "summary.json", summary)
    dump(out / "run.json", dict(freeze_sha256=digest(ROOT / FREEZE), started_unix=started,
                                wall_s=time.time() - started, python=sys.version, machine=platform.machine(),
                                platform=platform.platform(), process_cpu_s=time.process_time(),
                                maxrss_native_units=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss, rows=len(rows),
                                batches=len(splits), budgets=caps, source_archive_readback_failures=0,
                                scored_arms=sum(len(r["arms"]) for r in rows)))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--rewrite-only", action="store_true", help="Run the independent rewrite experiment after frozen scoring")
    p.add_argument("--freeze", action="store_true")
    p.add_argument("--extra", action="append", default=[])
    p.add_argument("--objects", type=Path, default=Path.home()/".cache/gamma/sixbit-delivery-v1/objects")
    p.add_argument("--out", type=Path, default=ROOT/"evidence")
    args = p.parse_args()
    if args.freeze:
        freeze(ROOT, args.extra)
    else:
        execute(args)


if __name__ == "__main__":
    main()
