#!/usr/bin/env python3
"""Build blinded pilot prompts, preflight pairs, and train-only practice/pricing prompts (G3).

Strictly read-only on JSON + SQLite inputs; zero model runs.
Prints aggregate counts and SHA-256 hashes ONLY (never prints questions, SQL, keys, or arm IDs).
Uses explicit `require()` checks raising ValueError (never `assert`, safe under `python -O`).

Usage:
    python3 -B make_prompts.py practice TRAIN_JSON ATIS_SQLITE OUT_DIR [--seed 20261229]
    python3 -B make_prompts.py preflight TRAIN_JSON DEV_JSON ATIS_SQLITE OUT_DIR [--dev-sha256 HEX]
    python3 -B make_prompts.py dev TRAIN_JSON DEV_JSON ATIS_SQLITE OUT_DIR --mode {pilot12,rest21,all33} --mix-seed-file SECRET [--seed 20261229] [--dev-sha256 HEX]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import sqlite3
from collections import Counter
from pathlib import Path
from typing import Any

import retention as ret

DEFAULT_SEED = 20261229
PILOT_PAIRS = 12
REST_PAIRS = 21
EXPECTED_DEV_CLEAN = 280
EXPECTED_D_FULL = 33
EXPECTED_DROPPED = 39
EXPECTED_FULL_BANK = 4347
PRACTICE_QUESTIONS = 2
PRICING_PAIRS = 12
HERE = Path(__file__).resolve().parent


def require(cond: bool, msg: str) -> None:
    """Fail-closed check that cannot be stripped by `python -O`."""
    if not cond:
        raise ValueError(msg)


def digest_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def digest_file(path: Path) -> str:
    return digest_bytes(path.read_bytes())


def write_new_text(path: Path, text: str) -> str:
    """Create a new file (refusing to overwrite) and return its SHA-256."""
    with path.open("x", encoding="utf-8") as fh:
        fh.write(text)
    return digest_file(path)


def compact_schema_from_sqlite(db_path: Path) -> str:
    """Deterministic compact `table(col1, col2, ...)` schema read strictly read-only."""
    con = sqlite3.connect(f"file:{db_path.resolve()}?mode=ro&immutable=1", uri=True)
    try:
        con.execute("pragma query_only=ON")
        con.execute("pragma trusted_schema=OFF")
        lines: list[str] = []
        for (tname,) in con.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"):
            cols = ", ".join(c[1] for c in con.execute(f'PRAGMA table_info("{tname}")'))
            lines.append(f"{tname}({cols})")
        require(len(lines) > 0, "empty SQLite schema")
        return "\n".join(lines)
    finally:
        con.close()


def format_prompt(
    template_text: str,
    schema_text: str,
    bank_rows: list[tuple[Any, ...]],
    indices: list[int],
    question: str,
    rival_mod: Any,
) -> str:
    """Render one prompt with identical shared opening (instruction + schema) before `{solved}`."""
    examples: list[str] = []
    for rank_i, idx in enumerate(indices, 1):
        ex_q, _ex_t, ex_vals, ex_sql, _ex_gid = bank_rows[idx]
        rendered_sql = rival_mod.render(ex_sql[0], ex_vals)
        examples.append(f"Example {rank_i}\nQuestion: {ex_q}\nSQL: {rendered_sql}")
    solved_block = "\n\n".join(examples)
    out = template_text.replace("{schema}", schema_text)
    require("{solved}" in out and "{question}" in out, "prompt.txt missing required placeholders")
    before_solved, after_solved = out.split("{solved}", 1)
    before_q, after_q = after_solved.split("{question}", 1)
    return before_solved + solved_block + before_q + question + after_q


def compute_full_bank_and_drops(
    train_groups: list[dict[str, Any]],
    db_path: Path,
    rival_mod: Any,
) -> tuple[list[tuple[Any, ...]], Any, frozenset[int], Any]:
    """Reproduce dfull.py exactly: 9/10 bank + 1/10 verifier determines the 39 dropped full-bank indices."""
    all_train = list(rival_mod.rows(train_groups, "train"))
    require(len(all_train) >= 10, "train JSON must have at least 10 questions")
    keep = [i for i in range(len(all_train)) if i % 10 != 0]
    nine_tenths = [all_train[i] for i in keep]
    run_sql = rival_mod.engine(db_path)

    st9, rk9 = ret.build_all_rankers(rival_mod, nine_tenths)
    _, ver_clean = ret.collect_clean_questions(all_train[::10], rival_mod, run_sql)
    require(len(ver_clean) > 0, "no clean verifier questions found")

    ok: Counter[int] = Counter()
    bad: Counter[int] = Counter()
    none_drop: frozenset[int] = frozenset()
    for q, ref in ver_clean:
        pat, vals = st9["parse"](q)
        for idx9 in rk9["nearest3"](q, none_drop):
            res = run_sql(st9["transfer"](idx9, pat, vals))
            if res == "cap":
                continue
            if res == ref:
                ok[idx9] += 1
            else:
                bad[idx9] += 1

    dropped_full = frozenset(keep[i] for i in bad if ok[i] + bad[i] >= 2 and bad[i] > ok[i])
    _, rk_full = ret.build_all_rankers(rival_mod, all_train)
    return all_train, rk_full["nearest3"], dropped_full, run_sql


def _collect_changed_dev(
    train_json: Path,
    dev_json: Path,
    db_path: Path,
    *,
    verify_sha256: bool,
    expected_dev_sha256: str | None,
    prompt_path: Path | None,
    rival_path: Path | None,
) -> dict[str, Any]:
    """Load verified train/dev/DB and build all changed clean dev prompt pairs."""
    require(train_json.is_file(), f"missing train JSON: {train_json}")
    require(dev_json.is_file(), f"missing dev JSON: {dev_json}")
    require(db_path.is_file(), f"missing SQLite DB: {db_path}")

    rival_mod, rival_sha = ret.load_rival_module(rival_path)
    train_bytes = train_json.read_bytes()
    dev_bytes = dev_json.read_bytes()
    train_sha = digest_bytes(train_bytes)
    dev_sha = digest_bytes(dev_bytes)
    db_sha = digest_file(db_path)
    require(train_sha != dev_sha, "train JSON and dev JSON must be distinct files")
    if verify_sha256:
        require(train_sha == ret.EXPECTED_TRAIN_SHA256, f"atis.train.json SHA-256 mismatch: {train_sha}")
        require(db_sha == ret.EXPECTED_SQLITE_SHA256, f"atis.sqlite SHA-256 mismatch: {db_sha}")
        require(rival_sha == ret.EXPECTED_RIVAL_SHA256, f"rival.py SHA-256 mismatch: {rival_sha}")
    if expected_dev_sha256 is not None:
        require(dev_sha == expected_dev_sha256, f"dev JSON SHA-256 mismatch: {dev_sha}")

    tmpl_p = prompt_path if prompt_path is not None else HERE / "prompt.txt"
    tmpl_text = tmpl_p.read_text(encoding="utf-8").strip()
    schema_text = compact_schema_from_sqlite(db_path)

    train_groups = json.loads(train_bytes.decode("utf-8"))
    dev_groups = json.loads(dev_bytes.decode("utf-8"))
    all_train, near_full, dropped_full, run_sql = compute_full_bank_and_drops(train_groups, db_path, rival_mod)

    dev_rows = list(rival_mod.rows(dev_groups, "dev"))
    changed_items: list[dict[str, Any]] = []
    none_drop: frozenset[int] = frozenset()
    clean_idx = 0
    for q, _tmp, vals, sql_list, _gid in dev_rows:
        refs = [run_sql(rival_mod.render(s, vals)) for s in sql_list]
        if not (type(refs[0]) is frozenset and bool(refs[0]) and len(set(refs)) == 1):
            continue
        base_idx = near_full(q, none_drop)
        ret_idx = near_full(q, dropped_full)
        if base_idx != ret_idx:
            base_prompt = format_prompt(tmpl_text, schema_text, all_train, base_idx, q, rival_mod)
            ret_prompt = format_prompt(tmpl_text, schema_text, all_train, ret_idx, q, rival_mod)
            changed_items.append({
                "clean_index": clean_idx,
                "base_prompt": base_prompt,
                "ret_prompt": ret_prompt,
                "ref_sql0": rival_mod.render(sql_list[0], vals),
            })
        clean_idx += 1

    if verify_sha256:
        require(len(all_train) == EXPECTED_FULL_BANK, f"expected {EXPECTED_FULL_BANK} in bank, got {len(all_train)}")
        require(len(dropped_full) == EXPECTED_DROPPED, f"expected {EXPECTED_DROPPED} dropped, got {len(dropped_full)}")
        require(clean_idx == EXPECTED_DEV_CLEAN, f"expected {EXPECTED_DEV_CLEAN} clean dev, got {clean_idx}")
        require(len(changed_items) == EXPECTED_D_FULL, f"expected {EXPECTED_D_FULL} changed dev, got {len(changed_items)}")
    else:
        require(len(changed_items) > 0, "no changed clean dev prompts found")

    return {
        "changed_items": changed_items,
        "dev_clean": clean_idx,
        "D_full": len(changed_items),
        "full_bank_size": len(all_train),
        "examples_dropped": len(dropped_full),
        "input_sha256": {
            "train_json": train_sha,
            "dev_json": dev_sha,
            "sqlite": db_sha,
            "rival_py": rival_sha,
            "prompt_txt": digest_file(tmpl_p),
        },
    }


def make_practice(
    train_json: Path,
    db_path: Path,
    out_dir: Path,
    *,
    seed: int = DEFAULT_SEED,
    verify_sha256: bool = True,
    prompt_path: Path | None = None,
    rival_path: Path | None = None,
) -> dict[str, Any]:
    """Generate 2 train-verifier practice prompts plus 24 train pricing prompts and all train sql[0] lengths."""
    require(train_json.is_file(), f"missing train JSON: {train_json}")
    require(db_path.is_file(), f"missing SQLite DB: {db_path}")
    rival_mod, rival_sha = ret.load_rival_module(rival_path)
    train_bytes = train_json.read_bytes()
    train_sha = digest_bytes(train_bytes)
    db_sha = digest_file(db_path)
    if verify_sha256:
        require(train_sha == ret.EXPECTED_TRAIN_SHA256, f"atis.train.json SHA-256 mismatch: {train_sha}")
        require(db_sha == ret.EXPECTED_SQLITE_SHA256, f"atis.sqlite SHA-256 mismatch: {db_sha}")
        require(rival_sha == ret.EXPECTED_RIVAL_SHA256, f"rival.py SHA-256 mismatch: {rival_sha}")

    tmpl_p = prompt_path if prompt_path is not None else HERE / "prompt.txt"
    tmpl_text = tmpl_p.read_text(encoding="utf-8").strip()
    schema_text = compact_schema_from_sqlite(db_path)

    train_groups = json.loads(train_bytes.decode("utf-8"))
    all_train = list(rival_mod.rows(train_groups, "train"))
    require(len(all_train) >= 10, "train JSON must have at least 10 questions")
    keep = [i for i in range(len(all_train)) if i % 10 != 0]
    nine_tenths = [all_train[i] for i in keep]
    run_sql = rival_mod.engine(db_path)
    _, rk9 = ret.build_all_rankers(rival_mod, nine_tenths)
    near9 = rk9["nearest3"]
    _, ver_clean = ret.collect_clean_questions(all_train[::10], rival_mod, run_sql)
    require(len(ver_clean) >= PRACTICE_QUESTIONS, "too few clean verifier questions for practice")

    rng = random.Random(seed)
    order = list(range(len(ver_clean)))
    rng.shuffle(order)

    # Practice: first 2 clean verifier questions (format and rate check only)
    prac_rows: list[dict[str, str]] = []
    for k, v_idx in enumerate(order[:PRACTICE_QUESTIONS]):
        q, _ref = ver_clean[v_idx]
        top3 = near9(q, frozenset())
        text = format_prompt(tmpl_text, schema_text, nine_tenths, top3, q, rival_mod)
        prac_rows.append({"id": f"prac-{k:02d}", "text": text})

    n_price = min(len(order), PRICING_PAIRS)
    price_rows: list[dict[str, str]] = []
    for k, v_idx in enumerate(order[:n_price]):
        q, _ref = ver_clean[v_idx]
        top3 = near9(q, frozenset())
        text = format_prompt(tmpl_text, schema_text, nine_tenths, top3, q, rival_mod)
        price_rows.append({"id": f"price-{2 * k:02d}", "text": text})
        price_rows.append({"id": f"price-{2 * k + 1:02d}", "text": text})

    sql0_rows = [
        {"id": f"sql-{i:04d}", "sql": rival_mod.render(sql_list[0], vals)}
        for i, (_q, _t, vals, sql_list, _g) in enumerate(all_train)
    ]

    out_dir.mkdir(parents=False, exist_ok=False)
    prac_sha = write_new_text(out_dir / "practice.jsonl", "".join(json.dumps(r) + "\n" for r in prac_rows))
    price_sha = write_new_text(out_dir / "pricing24.jsonl", "".join(json.dumps(r) + "\n" for r in price_rows))
    sql0_sha = write_new_text(out_dir / "train_sql0.jsonl", "".join(json.dumps(r) + "\n" for r in sql0_rows))

    return {
        "mode": "practice",
        "seed": seed,
        "practice_count": len(prac_rows),
        "pricing_prompt_count": len(price_rows),
        "train_sql0_count": len(sql0_rows),
        "input_sha256": {
            "train_json": train_sha,
            "sqlite": db_sha,
            "rival_py": rival_sha,
            "prompt_txt": digest_file(tmpl_p),
        },
        "output_sha256": {
            "practice.jsonl": prac_sha,
            "pricing24.jsonl": price_sha,
            "train_sql0.jsonl": sql0_sha,
        },
    }


def make_preflight(
    train_json: Path,
    dev_json: Path,
    db_path: Path,
    out_dir: Path,
    *,
    verify_sha256: bool = True,
    expected_dev_sha256: str | None = None,
    prompt_path: Path | None = None,
    rival_path: Path | None = None,
) -> dict[str, Any]:
    """Emit all 66 paired prompts (33 pairs) strictly for host token preflight before the draw."""
    info = _collect_changed_dev(
        train_json,
        dev_json,
        db_path,
        verify_sha256=verify_sha256,
        expected_dev_sha256=expected_dev_sha256,
        prompt_path=prompt_path,
        rival_path=rival_path,
    )
    lines: list[str] = []
    for k, item in enumerate(info["changed_items"]):
        lines.append(json.dumps({"id": f"pair-{k:02d}-a", "text": item["base_prompt"]}) + "\n")
        lines.append(json.dumps({"id": f"pair-{k:02d}-b", "text": item["ret_prompt"]}) + "\n")

    out_dir.mkdir(parents=False, exist_ok=False)
    pre_sha = write_new_text(out_dir / "preflight66.jsonl", "".join(lines))
    return {
        "mode": "preflight",
        "dev_clean": info["dev_clean"],
        "D_full": info["D_full"],
        "full_bank_size": info["full_bank_size"],
        "examples_dropped": info["examples_dropped"],
        "preflight_prompts": len(lines),
        "input_sha256": info["input_sha256"],
        "output_sha256": {"preflight66.jsonl": pre_sha},
    }


def make_dev_prompts(
    train_json: Path,
    dev_json: Path,
    db_path: Path,
    out_dir: Path,
    *,
    mode: str,
    mix_seed_file: Path,
    seed: int = DEFAULT_SEED,
    verify_sha256: bool = True,
    expected_dev_sha256: str | None = None,
    prompt_path: Path | None = None,
    rival_path: Path | None = None,
) -> dict[str, Any]:
    """Generate blinded, arm-mixed dev prompts (private mix seed) and sealed key.json for host execution."""
    require(mode in ("pilot12", "rest21", "all33"), f"invalid mode: {mode}")
    require(mix_seed_file.is_file(), f"missing private mix-seed file: {mix_seed_file}")
    mix_seed_bytes = mix_seed_file.read_bytes()
    require(len(mix_seed_bytes) > 0, "private mix-seed file must be non-empty")
    mix_seed_sha = digest_bytes(mix_seed_bytes)

    info = _collect_changed_dev(
        train_json,
        dev_json,
        db_path,
        verify_sha256=verify_sha256,
        expected_dev_sha256=expected_dev_sha256,
        prompt_path=prompt_path,
        rival_path=rival_path,
    )
    changed_items = info["changed_items"]
    d_full = info["D_full"]

    # Public draw seed selects which 12 vs 21 pairs of the 33 belong to pilot12 vs rest21
    draw_rng = random.Random(f"draw:{seed}")
    perm = list(range(d_full))
    draw_rng.shuffle(perm)

    if mode == "pilot12":
        require(d_full >= PILOT_PAIRS, f"only {d_full} changed prompts, need at least {PILOT_PAIRS}")
        selected_pos = perm[:PILOT_PAIRS]
        if verify_sha256:
            require(len(selected_pos) == PILOT_PAIRS, f"expected {PILOT_PAIRS} pairs")
    elif mode == "rest21":
        require(d_full > PILOT_PAIRS, f"no remaining prompts past {PILOT_PAIRS}")
        selected_pos = perm[PILOT_PAIRS:]
        if verify_sha256:
            require(len(selected_pos) == REST_PAIRS, f"expected {REST_PAIRS} pairs, got {len(selected_pos)}")
    else:
        selected_pos = perm
        if verify_sha256:
            require(len(selected_pos) == EXPECTED_D_FULL, f"expected {EXPECTED_D_FULL} pairs")

    entries: list[dict[str, Any]] = []
    for pair_id, pos in enumerate(selected_pos):
        item = changed_items[pos]
        entries.append({
            "pair_id": pair_id,
            "clean_index": item["clean_index"],
            "arm": "baseline",
            "text": item["base_prompt"],
            "ref_sql0": item["ref_sql0"],
        })
        entries.append({
            "pair_id": pair_id,
            "clean_index": item["clean_index"],
            "arm": "retained",
            "text": item["ret_prompt"],
            "ref_sql0": item["ref_sql0"],
        })

    # Arm mixing uses private seed digest (never the public draw seed alone)
    mix_rng = random.Random(f"mix:{mix_seed_sha}:{mode}")
    mix_rng.shuffle(entries)

    questions_jsonl_lines: list[str] = []
    key_records: dict[str, dict[str, Any]] = {}
    for seq_i, ent in enumerate(entries):
        rid = f"req-{seq_i:03d}"
        questions_jsonl_lines.append(json.dumps({"id": rid, "text": ent["text"]}) + "\n")
        key_records[rid] = {
            "pair_id": ent["pair_id"],
            "clean_index": ent["clean_index"],
            "arm": ent["arm"],
            "ref_sql0": ent["ref_sql0"],
        }

    out_dir.mkdir(parents=False, exist_ok=False)
    q_sha = write_new_text(out_dir / "questions.jsonl", "".join(questions_jsonl_lines))
    key_obj = {
        "mode": mode,
        "draw_seed": seed,
        "mix_seed_sha256": mix_seed_sha,
        "dev_clean": info["dev_clean"],
        "D_full": d_full,
        "full_bank_size": info["full_bank_size"],
        "examples_dropped": info["examples_dropped"],
        "n_pairs": len(selected_pos),
        "n_prompts": len(entries),
        "questions_sha256": q_sha,
        "input_sha256": info["input_sha256"],
        "records": key_records,
    }
    key_sha = write_new_text(out_dir / "key.json", json.dumps(key_obj, indent=2, sort_keys=True) + "\n")

    return {
        "mode": mode,
        "draw_seed": seed,
        "mix_seed_sha256": mix_seed_sha,
        "dev_clean": info["dev_clean"],
        "D_full": d_full,
        "full_bank_size": info["full_bank_size"],
        "examples_dropped": info["examples_dropped"],
        "n_pairs": len(selected_pos),
        "n_prompts": len(entries),
        "input_sha256": info["input_sha256"],
        "output_sha256": {
            "questions.jsonl": q_sha,
            "key.json": key_sha,
        },
    }


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_prac = sub.add_parser("practice", help="Build 2 train practice prompts + 24 train pricing prompts")
    p_prac.add_argument("train_json", type=Path)
    p_prac.add_argument("atis_sqlite", type=Path)
    p_prac.add_argument("out_dir", type=Path)
    p_prac.add_argument("--seed", type=int, default=DEFAULT_SEED)
    p_prac.add_argument("--allow-synthetic", action="store_true")

    p_pre = sub.add_parser("preflight", help="Build all 66 paired dev prompts for token preflight before draw")
    p_pre.add_argument("train_json", type=Path)
    p_pre.add_argument("dev_json", type=Path)
    p_pre.add_argument("atis_sqlite", type=Path)
    p_pre.add_argument("out_dir", type=Path)
    p_pre.add_argument("--dev-sha256", type=str, default=None)
    p_pre.add_argument("--allow-synthetic", action="store_true")

    p_dev = sub.add_parser("dev", help="Build blinded, arm-mixed dev prompts and private key.json")
    p_dev.add_argument("train_json", type=Path)
    p_dev.add_argument("dev_json", type=Path)
    p_dev.add_argument("atis_sqlite", type=Path)
    p_dev.add_argument("out_dir", type=Path)
    p_dev.add_argument("--mode", choices=("pilot12", "rest21", "all33"), required=True)
    p_dev.add_argument("--mix-seed-file", type=Path, required=True, help="Private host file seeding arm mixing")
    p_dev.add_argument("--seed", type=int, default=DEFAULT_SEED)
    p_dev.add_argument("--dev-sha256", type=str, default=None)
    p_dev.add_argument("--allow-synthetic", action="store_true")

    args = parser.parse_args(argv)
    if args.cmd == "practice":
        rep = make_practice(
            args.train_json,
            args.atis_sqlite,
            args.out_dir,
            seed=args.seed,
            verify_sha256=not args.allow_synthetic,
        )
    elif args.cmd == "preflight":
        rep = make_preflight(
            args.train_json,
            args.dev_json,
            args.atis_sqlite,
            args.out_dir,
            verify_sha256=not args.allow_synthetic,
            expected_dev_sha256=args.dev_sha256,
        )
    else:
        rep = make_dev_prompts(
            args.train_json,
            args.dev_json,
            args.atis_sqlite,
            args.out_dir,
            mode=args.mode,
            mix_seed_file=args.mix_seed_file,
            seed=args.seed,
            verify_sha256=not args.allow_synthetic,
            expected_dev_sha256=args.dev_sha256,
        )
    print(json.dumps(rep, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
