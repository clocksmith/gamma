#!/usr/bin/env python3
"""First-look check for ATIS lesson retention (G3, zero model runs).

Reuses ../atis_supply/rival.py directly for parsing, rendering, slot transfer, and read-only SQLite execution.
Emits strictly aggregate totals only (never prints questions, SQL text, keys, or group numbers).
Uses explicit `require()` checks raising ValueError (never `assert`, safe under `python -O`).

Usage:
    python3 -B retention.py TRAIN_JSON DEV_JSON ATIS_SQLITE [--dev-sha256 HEX] [--out REPORT.json]
    python3 -B retention.py --train-only TRAIN_JSON ATIS_SQLITE [--out REPORT.json]
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Callable

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression

EXPECTED_TRAIN_SHA256 = "f81f7c5eec6adde8ad7c5d79ecc79b9589e80e26573eabe239d1b41a71f00e36"
EXPECTED_SQLITE_SHA256 = "6cf29523bf21199282faaba386ff4e571d61cae6d2d60f1cdd10a5f53437c141"
EXPECTED_RIVAL_SHA256 = "ec45a6617b1c9c18bc0e939dfd3072844ed97497f9c35421290120ba37e785fc"
RIVAL_ORDER = ("nearest3", "diverse3", "bm25", "tfidf_logreg")
D_STOP_THRESHOLD = 14


def require(cond: bool, msg: str) -> None:
    """Fail-closed check that cannot be stripped by `python -O`."""
    if not cond:
        raise ValueError(msg)


def load_rival_module(rival_path: Path | None = None) -> tuple[Any, str]:
    """Load ../atis_supply/rival.py unchanged and return (module, sha256)."""
    path = rival_path if rival_path is not None else Path(__file__).resolve().parent.parent / "atis_supply" / "rival.py"
    require(path.is_file(), f"missing rival.py at {path}")
    sha = hashlib.sha256(path.read_bytes()).hexdigest()
    spec = importlib.util.spec_from_file_location("atis_supply_rival", str(path))
    require(spec is not None and spec.loader is not None, f"cannot load module spec from {path}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["atis_supply_rival"] = mod
    spec.loader.exec_module(mod)
    return mod, sha


def build_shared_bank_state(rival_mod: Any, bank: list[tuple[Any, ...]]) -> dict[str, Any]:
    """Build the reviewer's exact delexicalized vocabulary, scorer, parser, and slot transfer on `bank`."""
    lex: dict[tuple[str, ...], Counter[tuple[str, str]]] = defaultdict(Counter)
    source: list[tuple[list[str], tuple[str, ...], str, dict[str, Any], str]] = []
    counts: Counter[str] = Counter()

    for question, template, vals, sql, _gid in bank:
        counts.update(question.split())
        names: dict[str, str] = {}
        for k, tag, value in rival_mod.slots(template, vals):
            lex[tuple(value.lower().split())][(tag, value)] += 1
            names[k] = tag
        pattern = [names.get(k, k) for k in template.split()]
        sig = tuple(sorted(t for t in pattern if t.startswith("#")))
        source.append((pattern, sig, sql[0], vals, template))

    vocab = {
        s: c.most_common(1)[0][0]
        for s, c in lex.items()
        if len(s) > 1 or sum(c.values()) * 2 >= counts[s[0]]
    }
    longest = max((len(s) for s in vocab), default=1)
    score_fn = rival_mod.index([x[0] for x in source])

    def parse(question: str) -> tuple[list[str], dict[str, list[tuple[int, str]]]]:
        ts = question.lower().split()
        pat: list[str] = []
        values: dict[str, list[tuple[int, str]]] = defaultdict(list)
        i = 0
        while i < len(ts):
            matched = False
            n_match = 1
            tag = ""
            value = ""
            for n in range(min(longest, len(ts) - i), 0, -1):
                phrase = tuple(ts[i : i + n])
                if phrase in vocab:
                    tag, value = vocab[phrase]
                    n_match = n
                    matched = True
                    break
            if not matched:
                if ts[i].isascii() and ts[i].isdigit():
                    tag, value = "#num", ts[i]
                else:
                    pat.append(ts[i])
                    i += 1
                    continue
            values[tag].append((len(pat), value))
            pat.append(tag)
            i += n_match
        return pat, values

    def transfer(idx: int, pat: list[str], values: dict[str, list[tuple[int, str]]]) -> str:
        pattern, _, sql0, vals, template = source[idx]
        replacements: dict[str, str] = {}
        for j, key in enumerate(template.split()):
            if key not in vals:
                continue
            tag = pattern[j]
            opts = values.get(tag, ())
            if not opts:
                continue
            pos = pattern[:j].count(tag)
            if pos >= len(opts):
                continue
            if tag == "#city_name" and len(opts) == pattern.count(tag) == 2:
                def cue(t: list[str], k: int) -> int:
                    if k and t[k - 1] in ("from", "leaving", "departing"):
                        return -1
                    if k and t[k - 1] in ("to", "into", "arriving"):
                        return 1
                    return 0

                a, b = [cue(pattern, k) for k, w in enumerate(pattern) if w == tag]
                c, d = [cue(pat, k) for k, _v in opts]
                if (a - b) * (c - d) < 0:
                    pos = 1 - pos
            replacements.setdefault(key, opts[pos][1])
        return rival_mod.render(sql0, {**vals, **replacements})

    def nearest_scores(pat: list[str]) -> list[float]:
        sig = tuple(sorted(t for t in pat if t.startswith("#")))
        sc = score_fn(pat)
        for i, entry in enumerate(source):
            if sig != entry[1]:
                sc[i] *= 0.55
        return sc

    return {
        "source": source,
        "parse": parse,
        "transfer": transfer,
        "nearest_scores": nearest_scores,
        "gids": [row[4] for row in bank],
    }


def build_bm25_scorer(bank: list[tuple[Any, ...]], *, k1: float = 1.5, b: float = 0.75) -> Callable[[str], list[float]]:
    """Build standard Okapi BM25 scorer over plain lowercased bank question tokens."""
    docs = [row[0].lower().split() for row in bank]
    n_docs = len(docs)
    avgdl = sum(len(d) for d in docs) / float(max(1, n_docs))
    postings: dict[str, list[tuple[int, int]]] = defaultdict(list)
    doc_lens = [len(d) for d in docs]
    for i, d in enumerate(docs):
        tf = Counter(d)
        for term, cnt in tf.items():
            postings[term].append((i, cnt))
    idf = {
        term: math.log((n_docs - len(plist) + 0.5) / (len(plist) + 0.5) + 1.0)
        for term, plist in postings.items()
    }

    def score_query(question: str) -> list[float]:
        scores = [0.0] * n_docs
        for term in dict.fromkeys(question.lower().split()):
            if term not in postings:
                continue
            w_idf = idf[term]
            for doc_i, tf_val in postings[term]:
                denom = tf_val + k1 * (1.0 - b + b * (doc_lens[doc_i] / avgdl))
                scores[doc_i] += w_idf * (tf_val * (k1 + 1.0)) / max(1e-12, denom)
        return scores

    return score_query


def build_tfidf_logreg_ranker(bank: list[tuple[Any, ...]]) -> Callable[[str, frozenset[int]], list[int]]:
    """Fit supervised TF-IDF L2 logistic classifier ranking three distinct first-query SQL templates."""
    texts = [row[0] for row in bank]
    labels = [row[3][0] for row in bank]
    vec = TfidfVectorizer(lowercase=True, ngram_range=(1, 2), min_df=1, sublinear_tf=True)
    x_bank = vec.fit_transform(texts)

    tmpl_to_indices: dict[str, list[int]] = defaultdict(list)
    for i, sql0 in enumerate(labels):
        tmpl_to_indices[sql0].append(i)

    unique_labels = sorted(tmpl_to_indices.keys())
    clf: LogisticRegression | None = None
    if len(unique_labels) >= 2:
        clf = LogisticRegression(C=4.0, max_iter=200, solver="liblinear")
        clf.fit(x_bank, labels)
        classes = list(clf.classes_)
    else:
        classes = unique_labels

    # Cache per-query (ranked_classes, cos_sim) so unpruned & pruned calls use exact same weights with zero refit
    query_cache: dict[str, tuple[list[str], np.ndarray]] = {}

    def rank_for(question: str, dropped: frozenset[int]) -> list[int]:
        cached = query_cache.get(question)
        if cached is None:
            x_q = vec.transform([question])
            cos_sim = np.asarray((x_q @ x_bank.T).toarray()[0], dtype=np.float64)
            require(bool(np.all(np.isfinite(cos_sim))), "non-finite TF-IDF cosine similarity")
            if clf is not None:
                probs = np.asarray(clf.predict_proba(x_q)[0], dtype=np.float64)
                require(bool(np.all(np.isfinite(probs))), "non-finite TF-IDF classifier probabilities")
                order_c = sorted(range(len(classes)), key=lambda c_i: -float(probs[c_i]))
                ranked_classes = [classes[c_i] for c_i in order_c]
            else:
                ranked_classes = list(classes)
            cached = (ranked_classes, cos_sim)
            query_cache[question] = cached

        ranked_classes, cos_sim = cached
        chosen: list[int] = []
        for tmpl in ranked_classes:
            best_i = -1
            best_s = -1.0
            for idx in tmpl_to_indices[tmpl]:
                if idx in dropped:
                    continue
                s = float(cos_sim[idx])
                if s > best_s:
                    best_s = s
                    best_i = idx
            if best_i >= 0:
                chosen.append(best_i)
                if len(chosen) == 3:
                    break
        if len(chosen) < 3:
            # Fallback only if fewer than 3 distinct templates remain undropped (e.g. tiny synthetic bank)
            chosen_set = set(chosen)
            for idx in sorted(range(len(bank)), key=lambda i: -float(cos_sim[i])):
                if idx not in dropped and idx not in chosen_set:
                    chosen.append(idx)
                    chosen_set.add(idx)
                    if len(chosen) == 3:
                        break
        return chosen

    return rank_for


def build_all_rankers(
    rival_mod: Any,
    bank: list[tuple[Any, ...]],
) -> tuple[dict[str, Any], dict[str, Callable[[str, frozenset[int]], list[int]]]]:
    """Build all four ordinary 3-example rankers strictly on `bank`."""
    state = build_shared_bank_state(rival_mod, bank)
    gids = state["gids"]
    parse = state["parse"]
    nearest_scores = state["nearest_scores"]
    n_bank = len(bank)

    # Cache nearest117 ranked index orders per plain question (shared by nearest3 & diverse3)
    nearest_order_cache: dict[str, list[int]] = {}

    def get_nearest_order(question: str) -> list[int]:
        ord_list = nearest_order_cache.get(question)
        if ord_list is None:
            pat, _ = parse(question)
            sc = nearest_scores(pat)
            ord_list = sorted(range(n_bank), key=lambda i: -sc[i])
            nearest_order_cache[question] = ord_list
        return ord_list

    def rank_nearest3(question: str, dropped: frozenset[int]) -> list[int]:
        out: list[int] = []
        for idx in get_nearest_order(question):
            if idx not in dropped:
                out.append(idx)
                if len(out) == 3:
                    break
        return out

    def rank_diverse3(question: str, dropped: frozenset[int]) -> list[int]:
        out: list[int] = []
        seen_g: set[int] = set()
        order = get_nearest_order(question)
        for idx in order:
            if idx in dropped:
                continue
            g = gids[idx]
            if g not in seen_g:
                seen_g.add(g)
                out.append(idx)
                if len(out) == 3:
                    break
        if len(out) < 3:
            out_set = set(out)
            for idx in order:
                if idx not in dropped and idx not in out_set:
                    out.append(idx)
                    out_set.add(idx)
                    if len(out) == 3:
                        break
        return out

    bm25_scorer = build_bm25_scorer(bank)
    bm25_order_cache: dict[str, list[int]] = {}

    def rank_bm25(question: str, dropped: frozenset[int]) -> list[int]:
        order = bm25_order_cache.get(question)
        if order is None:
            sc = bm25_scorer(question)
            order = sorted(range(n_bank), key=lambda i: -sc[i])
            bm25_order_cache[question] = order
        out: list[int] = []
        for idx in order:
            if idx not in dropped:
                out.append(idx)
                if len(out) == 3:
                    break
        return out

    rank_tfidf = build_tfidf_logreg_ranker(bank)

    return state, {
        "nearest3": rank_nearest3,
        "diverse3": rank_diverse3,
        "bm25": rank_bm25,
        "tfidf_logreg": rank_tfidf,
    }


def collect_clean_questions(
    rows_iter: list[tuple[Any, ...]],
    rival_mod: Any,
    run_sql: Callable[[str], Any],
) -> tuple[int, list[tuple[str, frozenset[Any]]]]:
    """Filter questions whose SQL references all finish, return non-empty rows, and agree."""
    total = 0
    clean: list[tuple[str, frozenset[Any]]] = []
    for question, _tmp, vals, sql_list, _gid in rows_iter:
        total += 1
        refs = [run_sql(rival_mod.render(q, vals)) for q in sql_list]
        if type(refs[0]) is frozenset and bool(refs[0]) and len(set(refs)) == 1:
            clean.append((question, refs[0]))
    return total, clean


def run_retention_check(
    train_json_path: Path,
    sqlite_path: Path,
    *,
    dev_json_path: Path | None = None,
    verify_sha256: bool = True,
    expected_dev_sha256: str | None = None,
    rival_path: Path | None = None,
) -> dict[str, Any]:
    """Run Steps 1-3 on train (bank + verifier) and Step 4 first look on dev (if provided)."""
    t0_wall = time.perf_counter()
    t0_cpu = time.process_time()

    require(train_json_path.is_file(), f"missing train JSON: {train_json_path}")
    require(sqlite_path.is_file(), f"missing SQLite database: {sqlite_path}")
    if dev_json_path is not None:
        require(dev_json_path.is_file(), f"missing dev JSON: {dev_json_path}")

    rival_mod, rival_sha = load_rival_module(rival_path)
    train_bytes = train_json_path.read_bytes()
    sqlite_bytes = sqlite_path.read_bytes()
    train_sha = hashlib.sha256(train_bytes).hexdigest()
    sqlite_sha = hashlib.sha256(sqlite_bytes).hexdigest()
    dev_sha: str | None = None

    if verify_sha256:
        require(train_sha == EXPECTED_TRAIN_SHA256, f"atis.train.json SHA-256 mismatch: {train_sha}")
        require(sqlite_sha == EXPECTED_SQLITE_SHA256, f"atis.sqlite SHA-256 mismatch: {sqlite_sha}")
        require(rival_sha == EXPECTED_RIVAL_SHA256, f"rival.py SHA-256 mismatch: {rival_sha}")

    if dev_json_path is not None:
        dev_bytes = dev_json_path.read_bytes()
        dev_sha = hashlib.sha256(dev_bytes).hexdigest()
        require(dev_sha != train_sha, "train JSON and dev JSON must be distinct files")
        if expected_dev_sha256 is not None:
            require(dev_sha == expected_dev_sha256, f"dev JSON SHA-256 mismatch: {dev_sha}")

    train_groups = json.loads(train_bytes.decode("utf-8"))
    require(isinstance(train_groups, list) and len(train_groups) > 0, "train JSON must be a non-empty list")

    # Step 1: Bank = train without every tenth question; verifier = train[::10]
    all_train = list(rival_mod.rows(train_groups, "train"))
    require(len(all_train) >= 10, "train JSON must have at least 10 questions for [::10] split")
    verifier = all_train[::10]
    bank = [row for i, row in enumerate(all_train) if i % 10 != 0]
    require(len(bank) >= 3, "bank must have at least 3 examples")

    run_sql = rival_mod.engine(sqlite_path)
    verifier_total, verifier_clean = collect_clean_questions(verifier, rival_mod, run_sql)
    require(len(verifier_clean) > 0, "no clean verifier questions found")

    # Step 2: Fit all 4 ordinary rankers on bank and select the single rival on clean verifier
    state, rankers = build_all_rankers(rival_mod, bank)
    parse = state["parse"]
    transfer = state["transfer"]
    empty_dropped: frozenset[int] = frozenset()

    parsed_verifier = [parse(q) for q, _ in verifier_clean]
    rival_scores: dict[str, int] = {}
    for name in RIVAL_ORDER:
        rank_fn = rankers[name]
        hits = 0
        for (q, ref_rows), (pat, values) in zip(verifier_clean, parsed_verifier):
            top3 = rank_fn(q, empty_dropped)
            require(len(top3) > 0, f"ranker {name} returned empty list")
            pred_sql = transfer(top3[0], pat, values)
            if run_sql(pred_sql) == ref_rows:
                hits += 1
        rival_scores[name] = hits

    # Select strongest single rival; ties broken in exact fixed RIVAL_ORDER
    chosen_rival = RIVAL_ORDER[0]
    best_score = rival_scores[chosen_rival]
    for name in RIVAL_ORDER[1:]:
        if rival_scores[name] > best_score:
            best_score = rival_scores[name]
            chosen_rival = name

    # Step 3: Retention on clean verifier questions using the chosen rival's 3 examples
    chosen_rank = rankers[chosen_rival]
    right_counts = [0] * len(bank)
    wrong_counts = [0] * len(bank)
    interrupted_checks = 0

    for (q, ref_rows), (pat, values) in zip(verifier_clean, parsed_verifier):
        top3 = chosen_rank(q, empty_dropped)
        for idx in top3:
            res = run_sql(transfer(idx, pat, values))
            if res == "cap":
                interrupted_checks += 1
                continue
            if res == ref_rows:
                right_counts[idx] += 1
            else:
                wrong_counts[idx] += 1

    obs_counts = [r + w for r, w in zip(right_counts, wrong_counts)]
    dropped = frozenset(i for i in range(len(bank)) if obs_counts[i] >= 2 and wrong_counts[i] > right_counts[i])

    seen_0 = sum(1 for o in obs_counts if o == 0)
    seen_1 = sum(1 for o in obs_counts if o == 1)
    seen_2 = sum(1 for o in obs_counts if o == 2)
    seen_3p = sum(1 for o in obs_counts if o >= 3)

    retention_summary = {
        "bank_size": len(bank),
        "verifier_total": verifier_total,
        "verifier_clean": len(verifier_clean),
        "rival_top1_scores_on_verifier_clean": rival_scores,
        "chosen_rival": chosen_rival,
        "interrupted_verifier_checks_excluded": interrupted_checks,
        "observations_per_example": {
            "seen_0": seen_0,
            "seen_1": seen_1,
            "seen_2": seen_2,
            "seen_3_or_more": seen_3p,
            "seen_2_or_more": seen_2 + seen_3p,
        },
        "examples_dropped": len(dropped),
    }

    # Step 4: First look on dev (if dev JSON provided)
    dev_summary: dict[str, Any] | None = None
    verdict = "TRAIN_ONLY_CHECK"
    if dev_json_path is not None:
        dev_groups = json.loads(dev_json_path.read_bytes().decode("utf-8"))
        require(isinstance(dev_groups, list) and len(dev_groups) > 0, "dev JSON must be a non-empty list")
        dev_rows = list(rival_mod.rows(dev_groups, "dev"))
        dev_total, dev_clean = collect_clean_questions(dev_rows, rival_mod, run_sql)
        require(len(dev_clean) > 0, "no clean dev questions found")

        prompts_with_ge2 = 0
        changed_prompts = 0
        for q, _ref_rows in dev_clean:
            unpruned = chosen_rank(q, empty_dropped)
            pruned = chosen_rank(q, dropped)
            if any(obs_counts[i] >= 2 for i in unpruned):
                prompts_with_ge2 += 1
            if pruned != unpruned:
                changed_prompts += 1

        passed = changed_prompts >= D_STOP_THRESHOLD
        verdict = "PASS_FOR_12_PAIR_SCREEN_PLAN" if passed else "STOP_UNDER_14_CHANGED_PROMPTS"
        dev_summary = {
            "dev_total": dev_total,
            "dev_clean": len(dev_clean),
            "dev_prompts_with_example_seen_ge2": prompts_with_ge2,
            "D_changed_prompts": changed_prompts,
            "D_stop_threshold": D_STOP_THRESHOLD,
            "coverage_ended_design": prompts_with_ge2 < D_STOP_THRESHOLD,
            "passed_first_look": passed,
        }

    return {
        "verdict": verdict,
        "input_sha256": {
            "train_json": train_sha,
            "dev_json": dev_sha,
            "sqlite": sqlite_sha,
            "rival_py": rival_sha,
        },
        "train_retention": retention_summary,
        "dev_first_look": dev_summary,
        "elapsed_wall_seconds": round(time.perf_counter() - t0_wall, 3),
        "elapsed_cpu_seconds": round(time.process_time() - t0_cpu, 3),
    }


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--train-only", action="store_true", help="Run Steps 1-3 on train only (no dev JSON)")
    parser.add_argument("train_json", type=Path, help="Path to atis.train.json")
    parser.add_argument("second", type=Path, help="Path to dev JSON (or atis.sqlite if --train-only)")
    parser.add_argument("third", type=Path, nargs="?", default=None, help="Path to atis.sqlite (omitted if --train-only)")
    parser.add_argument("--dev-sha256", type=str, default=None, help="Optional expected SHA-256 of dev JSON")
    parser.add_argument("--out", type=Path, default=None, help="Optional aggregates-only JSON output path")
    parser.add_argument("--allow-synthetic", action="store_true", help="Skip ATIS SHA-256 pins (synthetic tests only)")
    args = parser.parse_args(argv)

    if args.train_only:
        require(args.third is None, "do not pass a third positional path with --train-only")
        dev_path = None
        db_path = args.second
    else:
        require(args.third is not None, "pass TRAIN_JSON DEV_JSON ATIS_SQLITE (or use --train-only)")
        dev_path = args.second
        db_path = args.third

    report = run_retention_check(
        args.train_json,
        db_path,
        dev_json_path=dev_path,
        verify_sha256=not args.allow_synthetic,
        expected_dev_sha256=args.dev_sha256,
    )
    payload = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.out is not None:
        args.out.write_text(payload, encoding="utf-8")
    print(payload, end="")


if __name__ == "__main__":
    main()
