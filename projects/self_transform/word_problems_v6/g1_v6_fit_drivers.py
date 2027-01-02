#!/usr/bin/env python3
"""G1 v6.5 Frozen Fit Drivers calling pinned score.py::Fit.

Provides the exact production execution drivers invoking pinned commit 75a72ac2c
projects/self_transform/word_problems/score.py (exact sha256 3d42f802 checked before import):
  - NO --bundle-json / --h-npy bypass in production CLI: every CLI invocation loads
    and validates real reader + seal artifacts via load_reader_split().
  - Hashes the EXACT loaded files: no duplicate --fit-*/--judge-* path options;
    records hashes of answers, states, states.meta, split, questions, prompt, tokenizer, seal,
    keys (where used), late check, and score.py.
  - Carries over 75a72ac2c run.py seal checks & fixed part per subcommand:
      * Verifies seal-v6.json against the host's posted --seal-sha256, and verifies
        questions.jsonl, prompt.json, tokenizer.json, split-{1250|1400}.jsonl, screen-folds.json,
        keys-screen.jsonl, and keys-fit-{1250|1400}.jsonl directly against seal-v6.json before use.
      * Hardcodes part='screen' for stage1-cv5, part='fit' for stage2-fit, and part='judge' for
        stage2-score (no free-text --part CLI flag).
      * stage2-score verifies all frozen fixed hashes (seal, split, questions, prompt, tokenizer,
        score.py, weights) match frozen_fit.json, carrying over run.py::loaded().
  - Sealed reading-group fold map:
      * stage1-cv5 reads the host's sealed screen-folds.json (verified against seal-v6.json),
        checking 25 reading groups of 16, exactly 5 per fold, reading_R 25x16, exact ID/order
        match with split's screen, zero related-group crossing, and fold_train_sizes == [320]*5.
  - Exact sealed reading order & block IDs enforced:
      * load_reader_split() asserts [r['id'] for r in answers] == [r['id'] for r in split if r['part'] == part]
        and monotonically ordered 16-item blocks (short block last) for screen, fit, and judge.
  - Exact Decimal(r['key']) matching 75a72ac2c run.py.
  - Learning-curve ValueError diagnostics recorded.
  - load_states_H() accepts BOTH float32 and float16 states binaries under 75a72ac2c run.py's
    exact token-row validation contract.

Pure ASCII. Requires numpy only when invoking real score.py::Fit or eigenspectrum SVD,
and tokenizers when running load_reader_split().
"""

from __future__ import annotations

import argparse
import collections
from decimal import Decimal
import hashlib
import importlib.util
import json
import math
import pathlib
import pickle
import re
import sys
from typing import Any

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import g1_v6_eval_stage2 as ev

PINNED_SCORE_PY_SHA256 = "3d42f8023ba9de144995ec9e2911f514a33514026c9cc537ee6ac3901965181b"
PLACES = ["l_out-17", "l_out-35", "l_out-47", "result_norm"]
STAGES = ["pass1", "pass2", "pass3", "final"]
SEALED_SCREEN_N = 400
SEALED_READING_GROUP_SIZE = 16
SEALED_N_FOLDS = 5
SEALED_GROUPS_PER_FOLD = 5
SEALED_TRAIN_PER_FOLD = 320
VALID_STAGE2_N_HALF: tuple[int, ...] = (1250, 1400)
# Erratum 4: every token on which the reader ends an answer or a sample; the basis for each is in G1_V6_ERRATUM_4.json.
READER_STOP_IDS: frozenset[int] = frozenset({
    199999,  # <|endoftext|>: a name that run_jupiter.sh resolves
    200006,  # <|content_model_end_sampling|>: the prompt, run_jupiter.sh, the vocabulary's EOS and EOT
    200010,  # <|end_message|>: the prompt, run_jupiter.sh
})
HEX64_RE = re.compile(r"^[0-9a-f]{64}$")


def sha256_file(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_pinned_score_module(score_py_path: pathlib.Path) -> Any:
    """Load commit 75a72ac2c word_problems/score.py after verifying its exact SHA-256 digest."""
    actual = sha256_file(score_py_path)
    if actual != PINNED_SCORE_PY_SHA256:
        raise ValueError(
            f"score.py sha256 mismatch: got {actual}, expected pinned {PINNED_SCORE_PY_SHA256}"
        )
    mod_name = "g1_v6_pinned_score"
    spec = importlib.util.spec_from_file_location(mod_name, str(score_py_path))
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Failed to load spec for {score_py_path}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = mod
    spec.loader.exec_module(mod)
    return mod


def _mix64(x: int) -> int:
    x = (x + 0x9E3779B97F4A7C15) % (2 ** 64)
    x = (x ^ (x >> 30)) * 0xBF58476D1CE4E5B9 % (2 ** 64)
    x = (x ^ (x >> 27)) * 0x94D049BB133111EB % (2 ** 64)
    return x ^ (x >> 31)


def _sample_seed(ident: str, k: int, base: int) -> int:
    h = 0xCBF29CE484222325 ^ _mix64(base)
    for c in json.dumps(ident).encode("utf-8") + b"\xff":
        h = (h ^ c) * 0x100000001B3 % (2 ** 64)
    return _mix64((h ^ k) * 0x100000001B3 % (2 ** 64))


def verify_seal_v6(
    seal_json_path: pathlib.Path,
    *,
    expected_seal_sha256: str,
    questions_jsonl: pathlib.Path,
    split_jsonl: pathlib.Path,
    prompt_json: pathlib.Path,
    tokenizer_json: pathlib.Path,
    expected_split_name: str | None = None,
    keys_jsonl: pathlib.Path | None = None,
    expected_keys_name: str | None = None,
    screen_folds_json: pathlib.Path | None = None,
) -> tuple[dict[str, Any], dict[str, str]]:
    """Verify seal-v6.json against the host's posted sha256 AND verify all loaded files against seal-v6.json."""
    if not isinstance(expected_seal_sha256, str) or not HEX64_RE.match(expected_seal_sha256):
        raise ValueError(f"Invalid --seal-sha256 (expected 64-char hex): {expected_seal_sha256!r}")
    actual_seal_sha = sha256_file(seal_json_path)
    if actual_seal_sha != expected_seal_sha256:
        raise ValueError(f"seal-v6.json sha256 mismatch against posted --seal-sha256: {actual_seal_sha} != {expected_seal_sha256}")

    seal = json.loads(seal_json_path.read_text(encoding="utf-8"))
    if seal.get("record") != "g1_v6_split_seal":
        raise ValueError(f"Invalid seal-v6.json record type: {seal.get('record')!r}")
    inputs = seal.get("inputs")
    if not isinstance(inputs, dict):
        raise ValueError("seal-v6.json missing 'inputs' dict")
    files = seal.get("files")
    if not isinstance(files, dict):
        raise ValueError("seal-v6.json missing 'files' dict")

    q_sha = sha256_file(questions_jsonl)
    if q_sha != inputs.get("questions.jsonl"):
        raise ValueError(f"questions.jsonl sha256 mismatch against seal-v6.json: {q_sha} != {inputs.get('questions.jsonl')!r}")

    p_sha = sha256_file(prompt_json)
    if p_sha != inputs.get("PROMPT"):
        raise ValueError(f"prompt.json sha256 mismatch against seal-v6.json: {p_sha} != {inputs.get('PROMPT')!r}")

    t_sha = sha256_file(tokenizer_json)
    if t_sha != inputs.get("TOKENIZER"):
        raise ValueError(f"tokenizer.json sha256 mismatch against seal-v6.json: {t_sha} != {inputs.get('TOKENIZER')!r}")

    if expected_split_name is not None and split_jsonl.name != expected_split_name:
        raise ValueError(f"Expected split file {expected_split_name!r}, got {split_jsonl.name!r}")
    if split_jsonl.name not in ("split-1250.jsonl", "split-1400.jsonl"):
        raise ValueError(f"Split file name must be split-1250.jsonl or split-1400.jsonl, got {split_jsonl.name!r}")
    sp_sha = sha256_file(split_jsonl)
    if sp_sha != files.get(split_jsonl.name):
        raise ValueError(f"{split_jsonl.name} sha256 mismatch against seal-v6.json: {sp_sha} != {files.get(split_jsonl.name)!r}")

    hashes: dict[str, str] = {
        "seal_json_sha256": actual_seal_sha,
        "questions_sha256": q_sha,
        "prompt_sha256": p_sha,
        "tokenizer_sha256": t_sha,
        "split_sha256": sp_sha,
    }

    if keys_jsonl is not None:
        if expected_keys_name is not None and keys_jsonl.name != expected_keys_name:
            raise ValueError(f"Expected keys file {expected_keys_name!r}, got {keys_jsonl.name!r}")
        k_sha = sha256_file(keys_jsonl)
        if k_sha != files.get(keys_jsonl.name):
            raise ValueError(f"{keys_jsonl.name} sha256 mismatch against seal-v6.json: {k_sha} != {files.get(keys_jsonl.name)!r}")
        hashes["keys_sha256"] = k_sha

    if screen_folds_json is not None:
        if screen_folds_json.name != "screen-folds.json":
            raise ValueError(f"Expected screen-folds.json, got {screen_folds_json.name!r}")
        sf_sha = sha256_file(screen_folds_json)
        if sf_sha != files.get("screen-folds.json"):
            raise ValueError(
                f"screen-folds.json sha256 mismatch against seal-v6.json: {sf_sha} != {files.get('screen-folds.json')!r}"
            )
        hashes["screen_folds_sha256"] = sf_sha

    return seal, hashes


def load_and_verify_screen_folds(
    screen_folds_json: pathlib.Path,
    seal: dict[str, Any],
    rows: list[dict[str, Any]],
) -> tuple[list[int], str]:
    """Load and validate sealed screen-folds.json against seal-v6.json and split screen rows."""
    sf_sha = sha256_file(screen_folds_json)
    expected_sha = (seal.get("files") or {}).get("screen-folds.json")
    if sf_sha != expected_sha:
        raise ValueError(f"screen-folds.json sha256 mismatch: {sf_sha} != {expected_sha!r}")

    sf = json.loads(screen_folds_json.read_text(encoding="utf-8"))
    if sf.get("reading_group_size") != SEALED_READING_GROUP_SIZE:
        raise ValueError(f"Expected reading_group_size={SEALED_READING_GROUP_SIZE}, got {sf.get('reading_group_size')!r}")
    if sf.get("folds") != SEALED_N_FOLDS:
        raise ValueError(f"Expected folds={SEALED_N_FOLDS}, got {sf.get('folds')!r}")

    rg_list = sf.get("reading_groups")
    expected_n_rg = SEALED_SCREEN_N // SEALED_READING_GROUP_SIZE  # 25
    if not isinstance(rg_list, list) or len(rg_list) != expected_n_rg:
        raise ValueError(f"Expected {expected_n_rg} reading_groups, got {len(rg_list) if isinstance(rg_list, list) else type(rg_list)}")

    fold_counts: collections.Counter[int] = collections.Counter()
    flat_ids: list[str] = []
    fold_of_id: dict[str, int] = {}
    for expected_k, rg in enumerate(rg_list):
        if rg.get("k") != expected_k:
            raise ValueError(f"reading_groups[{expected_k}] has k={rg.get('k')!r}")
        fld = rg.get("fold")
        if isinstance(fld, bool) or not isinstance(fld, int) or not (0 <= fld < SEALED_N_FOLDS):
            raise ValueError(f"Invalid fold {fld!r} in reading_group k={expected_k}")
        ids = rg.get("ids")
        if not isinstance(ids, list) or len(ids) != SEALED_READING_GROUP_SIZE:
            raise ValueError(f"reading_group k={expected_k} does not hold {SEALED_READING_GROUP_SIZE} IDs")
        fold_counts[fld] += 1
        for x in ids:
            sid = str(x)
            if sid in fold_of_id:
                raise ValueError(f"Duplicate ID {sid!r} in screen-folds.json")
            fold_of_id[sid] = fld
            flat_ids.append(sid)

    if dict(fold_counts) != {f: SEALED_GROUPS_PER_FOLD for f in range(SEALED_N_FOLDS)}:
        raise ValueError(f"Expected exactly {SEALED_GROUPS_PER_FOLD} reading groups per fold 0..4, got {dict(fold_counts)}")

    row_ids = [str(r["id"]) for r in rows]
    if len(row_ids) != SEALED_SCREEN_N or flat_ids != row_ids:
        raise ValueError("screen-folds.json flattened IDs/order do not match split screen rows in exact sealed order")

    # Verify reading_R (25 blocks of 16 covering the exact same 400 screen IDs) matches split_v6.py
    reading_r = sf.get("reading_R")
    if (
        not isinstance(reading_r, list)
        or len(reading_r) != expected_n_rg
        or any(not isinstance(b, list) or len(b) != SEALED_READING_GROUP_SIZE for b in reading_r)
        or sorted(str(x) for b in reading_r for x in b) != sorted(row_ids)
    ):
        raise ValueError("screen-folds.json reading_R is missing or does not hold 25 blocks of 16 covering the screen IDs")

    # Verify zero related split group crosses folds
    grp_folds: dict[str, set[int]] = {}
    for r in rows:
        grp_folds.setdefault(str(r["group"]), set()).add(fold_of_id[str(r["id"])])
    bad_grps = [g for g, fs in grp_folds.items() if len(fs) != 1]
    if bad_grps:
        raise ValueError(f"Related groups cross sealed folds: {bad_grps[:5]}")

    folds = [fold_of_id[rid] for rid in row_ids]
    return folds, sf_sha


def load_states_H(
    states_bin: pathlib.Path,
    meta_json: pathlib.Path,
    answer_rows: list[dict[str, Any]],
    digit_steps: list[int | None],
) -> Any:
    """Load [N, 8, n_embd] states (last_question_token + last digit token) from float32 or float16 dump."""
    import numpy as np

    meta = json.loads(meta_json.read_text(encoding="utf-8"))
    dtype_str = meta.get("dtype")
    if dtype_str not in ("float16", "float32"):
        raise ValueError(f"Unsupported states dtype: {dtype_str!r}")
    if meta.get("endian") != "little" or meta.get("stages") != STAGES or meta.get("tensor_names") != PLACES:
        raise ValueError("States metadata form mismatch (endian/stages/tensor_names)")

    elem_bytes = 4 if dtype_str == "float32" else 2
    np_dtype = np.float32 if dtype_str == "float32" else np.float16
    wide = int(meta["n_embd"])
    items_m = meta["items"]
    if len(items_m) != len(answer_rows) or len(digit_steps) != len(answer_rows):
        raise ValueError("Length mismatch across states meta, answer_rows, and digit_steps")

    at = 0
    for r, m in zip(answer_rows, items_m):
        if m["id"] != r["id"]:
            raise ValueError(f"States item ID mismatch: {m['id']} != {r['id']}")
        n_q = int(r["n_question"])
        ans_ids = r["answer_ids"]
        want = [("last_question_token", -1, n_q - 1, r["prompt_ids"][-1])] + [
            ("answer_token", j, n_q + j, t) for j, t in enumerate(ans_ids)
        ]
        have = [(p["kind"], p["answer_step"], p["pos"], p["token_id"]) for p in m["positions"]]
        if m["row_offset"] != at or m["n_rows"] != len(want) or have != want:
            raise ValueError(f"{r['id']}: states rows do not match written tokens")
        if any(p["row"] != at + j or p["valid"] is not True for j, p in enumerate(m["positions"])):
            raise ValueError(f"{r['id']}: invalid state row index/flag")
        at += len(want)

    if at != int(meta["total_rows"]) or states_bin.stat().st_size != at * 4 * wide * elem_bytes:
        raise ValueError("States binary byte size mismatch")

    mm = np.memmap(states_bin, np_dtype, mode="r", shape=(at, 4, wide))
    H = np.zeros((len(answer_rows), 8, wide), dtype=np.float32)
    for i, (m, step) in enumerate(zip(items_m, digit_steps)):
        if step is None:
            continue
        row_q = mm[m["row_offset"]]
        row_d = mm[m["row_offset"] + 1 + int(step)]
        H[i, :4, :] = row_q
        H[i, 4:, :] = row_d
    if not np.isfinite(H).all():
        raise ValueError("Non-finite value found in extracted H states")
    return H


def load_reader_split(
    score_mod: Any,
    *,
    answers_jsonl: pathlib.Path,
    states_bin: pathlib.Path,
    states_meta_json: pathlib.Path,
    questions_jsonl: pathlib.Path,
    split_jsonl: pathlib.Path,
    part_name: str,
    prompt_json: pathlib.Path,
    tokenizer_json: pathlib.Path,
    keys_jsonl: pathlib.Path | None = None,
) -> tuple[list[dict[str, Any]], Any, list[int] | None]:
    """Load and validate raw reader outputs for one split part in exact sealed row and block order."""
    from tokenizers import Tokenizer  # lazy import: stdlib-only environments skip this

    if part_name not in ("screen", "fit", "judge"):
        raise ValueError(f"Invalid split part_name: {part_name!r}")

    prompt = json.loads(prompt_json.read_text(encoding="utf-8"))
    tok = Tokenizer.from_file(str(tokenizer_json))
    sample_count = int(prompt["sample_count"])
    ends = {tok.token_to_id(x) for x in prompt["stop_tokens"]}
    if None in ends:
        raise ValueError("Unknown stop token in prompt.json")
    ends |= READER_STOP_IDS
    opening = tok.encode(prompt["opening_text"], add_special_tokens=False).ids
    special = set(tok.get_added_tokens_decoder())
    digits = {i for t, i in tok.get_vocab().items() if any("0" <= c <= "9" for c in t)} - special

    split_rows = [json.loads(l) for l in split_jsonl.read_text(encoding="utf-8").splitlines() if l.strip()]
    split_part_list = [r for r in split_rows if r["part"] == part_name]
    split_part_ids = [r["id"] for r in split_part_list]
    split_part = {r["id"]: r for r in split_part_list}

    # Verify sealed block IDs are monotonically ordered blocks of 16 (short block last)
    blocks_seq = [r.get("block") for r in split_part_list]
    if any(isinstance(b, bool) or not isinstance(b, int) or b < 0 for b in blocks_seq):
        raise ValueError(f"split part {part_name!r} missing valid integer 'block' IDs")
    if blocks_seq != sorted(blocks_seq):
        raise ValueError(f"split part {part_name!r} rows are not in monotonic sealed block order")
    blk_counts = collections.Counter(blocks_seq)
    n_part = len(split_part_list)
    want_sizes = [SEALED_READING_GROUP_SIZE] * (n_part // SEALED_READING_GROUP_SIZE) + (
        [n_part % SEALED_READING_GROUP_SIZE] if (n_part % SEALED_READING_GROUP_SIZE) else []
    )
    if [blk_counts[k] for k in range(len(blk_counts))] != want_sizes:
        raise ValueError(f"split part {part_name!r} block sizes do not match 16-each with short block last")

    q_map = {
        r["id"]: r["question"]
        for r in (json.loads(l) for l in questions_jsonl.read_text(encoding="utf-8").splitlines() if l.strip())
    }
    ans_rows = [json.loads(l) for l in answers_jsonl.read_text(encoding="utf-8").splitlines() if l.strip()]

    # Enforce EXACT sequence order equality against the sealed split part
    ans_ids_list = [r["id"] for r in ans_rows]
    if len(set(ans_ids_list)) != len(ans_ids_list) or ans_ids_list != split_part_ids:
        raise ValueError(
            f"answers.jsonl IDs/order do not match sealed split part {part_name!r} in exact order "
            f"(got {len(ans_ids_list)} vs expected {len(split_part_ids)})"
        )

    def _parse_val(who: str, ids: list[int], text: str, reason: str) -> Any:
        ended = bool(ids) and ids[-1] in ends
        mine = tok.decode(ids, skip_special_tokens=True)
        if (
            mine != text
            or any(t in ends for t in ids[:-1])
            or len(ids) > score_mod.CAP
            or reason not in (("eos", "stop_token") if ended else ("max_tokens",))
            or (not ended and len(ids) != score_mod.CAP)
        ):
            raise ValueError(f"{who}: text, tokens and stop_reason disagree")
        return None if any(t in special for t in ids[:-1]) else score_mod.parse(mine, ended)

    rows: list[dict[str, Any]] = []
    digit_steps: list[int | None] = []
    for r in ans_rows:
        rid = r["id"]
        if r.get("faults") != {}:
            raise ValueError(f"{rid}: planted fault active")
        q_text = q_map[rid]
        want_prompt = opening + tok.encode(q_text + prompt["question_suffix_text"], add_special_tokens=False).ids
        if r["prompt_ids"] != want_prompt or int(r["n_question"]) != len(want_prompt):
            raise ValueError(f"{rid}: prompt_ids mismatch")
        g = r["generated"]
        if [t["token"] for t in g] != r["answer_ids"] or [t["pos"] for t in g] != list(range(len(r["answer_ids"]))):
            raise ValueError(f"{rid}: generated token list mismatch")
        samps = r.get("samples", [])
        if [(x["sample_idx"], x["seed"]) for x in samps] != [(k, _sample_seed(rid, k, score_mod.SEED)) for k in range(sample_count)]:
            raise ValueError(f"{rid}: sample indices or seeds mismatch")
        val = _parse_val(rid, r["answer_ids"], r["answer_text"], r["stop_reason"])
        s_vals = [_parse_val(rid, x["token_ids"], x["text"], x["stop_reason"]) for x in samps]
        rows.append({
            "id": rid,
            "group": str(split_part[rid]["group"]),
            "question": q_text,
            "value": None if val is None else str(val),
            "logp": [float(t["logp"]) for t in g],
            "margin": [float(t["margin"]) for t in g],
            "entropy": [float(t["entropy"]) for t in g],
            "yes_no": float(r["yes_no"]["log_odds"]),
            "samples": [None if v is None else str(v) for v in s_vals],
        })
        if val is None:
            digit_steps.append(None)
        else:
            digit_steps.append(max(j for j, t in enumerate(r["answer_ids"]) if t in digits))

    H = load_states_H(states_bin, states_meta_json, ans_rows, digit_steps)
    y_wrong: list[int] | None = None
    if keys_jsonl is not None:
        key_rows = [json.loads(l) for l in keys_jsonl.read_text(encoding="utf-8").splitlines() if l.strip()]
        # Exact Decimal(kr["key"]) matching 75a72ac2c run.py verbatim
        k_map = {str(kr["id"]): Decimal(kr["key"]) for kr in key_rows}
        if set(ans_ids_list) != set(k_map.keys()):
            raise ValueError("keys_jsonl IDs do not match answers_jsonl 1-to-1")
        y_wrong = [
            1 if (r["value"] is None or Decimal(r["value"]) != k_map[r["id"]]) else 0
            for r in rows
        ]
    return rows, H, y_wrong


def compute_eigenspectrum_diagnostic(H_valid_final: Any) -> dict[str, Any]:
    """Compute centered covariance effective rank r_eff and top-64 variance share (zero labels used)."""
    import numpy as np

    X = np.asarray(H_valid_final, dtype=np.float64)
    if X.ndim != 2 or X.shape[0] < 2:
        raise ValueError(f"Invalid matrix shape for eigenspectrum: {X.shape}")
    Xc = X - X.mean(axis=0, keepdims=True)
    s = np.linalg.svd(Xc, full_matrices=False, compute_uv=False)
    eig = s * s
    tot = float(math.fsum(eig.tolist()))
    if tot <= 0.0:
        return {"n_valid": int(X.shape[0]), "d": int(X.shape[1]), "effective_rank": 0.0, "top16_var_share": 0.0, "top64_var_share": 0.0}
    sq_sum = float(math.fsum((e * e) for e in eig.tolist()))
    r_eff = (tot * tot) / sq_sum if sq_sum > 0.0 else 0.0
    top16 = float(math.fsum(eig[:16].tolist())) / tot
    top64 = float(math.fsum(eig[:64].tolist())) / tot
    return {
        "n_valid": int(X.shape[0]),
        "d": int(X.shape[1]),
        "effective_rank": round(r_eff, 2),
        "top16_var_share": round(top16, 4),
        "top64_var_share": round(top64, 4),
    }


def _slice_evidence(data: dict[str, Any], idxs: list[int]) -> dict[str, Any]:
    return {k: v[idxs] for k, v in data.items()}


def run_stage1_cv5(
    score_mod: Any,
    rows: list[dict[str, Any]],
    H: Any,
    y_wrong: list[int],
    folds: list[int],
    *,
    expected_n_train_per_fold: int = SEALED_TRAIN_PER_FOLD,
    screen_folds_sha256: str | None = None,
    learning_curve_sizes: tuple[int, ...] = (80, 160, 240, 320),
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Driver 1: balanced 5-fold CV over sealed screen-folds.json (exact train=320 per fold)."""
    import numpy as np

    n = len(rows)
    if n == 0 or len(y_wrong) != n or len(folds) != n:
        raise ValueError(f"Row/label/folds length mismatch: rows={n}, y_wrong={len(y_wrong)}, folds={len(folds)}")
    if set(folds) != {0, 1, 2, 3, 4}:
        raise ValueError(f"Stage 1 5-fold CV requires folds 0..4 populated, got {sorted(set(folds))}")

    data = score_mod.table(rows)
    data["H"] = H
    groups = [str(r["group"]) for r in rows]
    group_arr = np.array(groups)
    valid_arr = np.array([1 if r["value"] is not None else 0 for r in rows], dtype=int)
    y_arr = np.array([1.0 if (v == 0 or int(yw) != 0) else 0.0 for v, yw in zip(valid_arr.tolist(), y_wrong)], dtype=float)

    # Assert zero related group crosses folds
    grp_seen: dict[str, int] = {}
    for g, fl in zip(groups, folds):
        if g in grp_seen and grp_seen[g] != fl:
            raise ValueError(f"Related group {g!r} crosses folds {grp_seen[g]} and {fl}")
        grp_seen[g] = fl

    oof_oth = [0.0] * n
    oof_ot = [0.0] * n
    fold_train_sizes: list[int] = []
    fold_states_joined: list[bool] = []

    lc_oof_oth: dict[int, list[float]] = {sz: [0.0] * n for sz in learning_curve_sizes}
    lc_oof_ot: dict[int, list[float]] = {sz: [0.0] * n for sz in learning_curve_sizes}
    lc_available: dict[int, bool] = {sz: True for sz in learning_curve_sizes}
    lc_errors: dict[int, list[str]] = {sz: [] for sz in learning_curve_sizes}

    for f in range(5):
        te_idx = [i for i in range(n) if folds[i] == f]
        tr_idx = [i for i in range(n) if folds[i] != f]
        if len(tr_idx) != expected_n_train_per_fold:
            raise ValueError(f"Fold {f} has n_train={len(tr_idx)}, expected exact {expected_n_train_per_fold}")
        fold_train_sizes.append(len(tr_idx))

        fit_full = score_mod.Fit(_slice_evidence(data, tr_idx), y_arr[tr_idx], group_arr[tr_idx], valid_arr[tr_idx])
        fold_states_joined.append(bool(fit_full.choice["O+T+H"] != fit_full.choice["O+T"]))
        preds = fit_full.predict(_slice_evidence(data, te_idx), group_arr[te_idx], valid_arr[te_idx])
        for pos, i in enumerate(te_idx):
            oof_oth[i] = float(preds["O+T+H"][pos])
            oof_ot[i] = float(preds["O+T"][pos])

        tr_groups_ordered = sorted(
            {groups[i] for i in tr_idx},
            key=lambda g: hashlib.sha256(f"lc_order:{f}:{g}".encode("ascii")).hexdigest(),
        )
        by_g: dict[str, list[int]] = {}
        for i in tr_idx:
            by_g.setdefault(groups[i], []).append(i)

        for sz in learning_curve_sizes:
            if sz >= len(tr_idx):
                for pos, i in enumerate(te_idx):
                    lc_oof_oth[sz][i] = float(preds["O+T+H"][pos])
                    lc_oof_ot[sz][i] = float(preds["O+T"][pos])
                continue
            sub_idx: list[int] = []
            for g in tr_groups_ordered:
                if len(sub_idx) >= sz:
                    break
                sub_idx.extend(by_g[g])
            try:
                sub_fit = score_mod.Fit(_slice_evidence(data, sub_idx), y_arr[sub_idx], group_arr[sub_idx], valid_arr[sub_idx])
                sub_pred = sub_fit.predict(_slice_evidence(data, te_idx), group_arr[te_idx], valid_arr[te_idx])
                for pos, i in enumerate(te_idx):
                    lc_oof_oth[sz][i] = float(sub_pred["O+T+H"][pos])
                    lc_oof_ot[sz][i] = float(sub_pred["O+T"][pos])
            except ValueError as exc:
                # Record exact error message rather than silently swallowing
                lc_available[sz] = False
                lc_errors[sz].append(f"fold_{f}: {exc}")

    screen_items: list[dict[str, Any]] = []
    for i, r in enumerate(rows):
        v = bool(valid_arr[i] == 1)
        w = True if not v else bool(y_arr[i] > 0.5)
        screen_items.append({
            "id": r["id"],
            "group": groups[i],
            "valid": v,
            "wrong": w,
            "cv5_oof_scores": {
                "O+T+H": oof_oth[i],
                "O+T": oof_ot[i],
            },
        })

    ones = [1] * n
    lc_points = []
    for sz in learning_curve_sizes:
        if not lc_available[sz]:
            lc_points.append({"n_train_target": int(sz), "available": False, "errors": lc_errors[sz]})
            continue
        flat = [
            {
                "valid": screen_items[i]["valid"],
                "wrong": screen_items[i]["wrong"],
                "O+T+H": lc_oof_oth[sz][i],
                "O+T": lc_oof_ot[sz][i],
            }
            for i in range(n)
        ]
        gh, _, ah = ev.eval_arm_exact(flat, "O+T+H", ones, n)
        got, _, aot = ev.eval_arm_exact(flat, "O+T", ones, n)
        lc_points.append({
            "n_train_target": int(sz),
            "available": True,
            "oof_grid_lead_vs_ot": round(gh - got, 6),
            "oof_dauc_vs_ot": round(ah - aot, 6),
        })

    valid_mask = valid_arr == 1
    H_arr = np.asarray(H, dtype=np.float32)
    spec_diag = compute_eigenspectrum_diagnostic(H_arr[valid_mask, -1, :]) if int(valid_mask.sum()) >= 2 else None

    diag = {
        "schema_version": "1.0",
        "record_type": "g1_v6_5_stage1_learning_curve_and_spectrum",
        "n_screen": int(n),
        "n_folds": 5,
        "fold_train_sizes": fold_train_sizes,
        "screen_folds_sha256": screen_folds_sha256,
        "fold_states_joined_count": sum(1 for x in fold_states_joined if x),
        "learning_curve": lc_points,
        "eigenspectrum_final_state_valid": spec_diag,
    }
    return screen_items, diag


def run_stage2_fit(
    score_mod: Any,
    score_py_sha256: str,
    rows_fit: list[dict[str, Any]],
    H_fit: Any,
    y_fit_wrong: list[int],
    *,
    selected_stage2_n_half: int,
    stage1_gate_path: pathlib.Path,
    fit_late_check_path: pathlib.Path,
    loaded_hashes: dict[str, str],
    out_pkl_path: pathlib.Path,
    out_meta_path: pathlib.Path,
    out_early_stop_verdict_path: pathlib.Path | None = None,
) -> dict[str, Any]:
    """Stage 2 fit driver: single locked score.py::Fit on N_fit with early-stop check."""
    import numpy as np

    s1_gate = json.loads(stage1_gate_path.read_text(encoding="utf-8"))
    if s1_gate.get("result") != "proceed_to_stage2" or s1_gate.get("pass") is not True:
        raise ValueError(f"Refusing Stage 2 fit: Stage 1 gate did not pass ({s1_gate.get('result')!r})")

    gate_n_half = (s1_gate.get("price") or {}).get("selected_stage2_n_half")
    if gate_n_half != selected_stage2_n_half or selected_stage2_n_half not in VALID_STAGE2_N_HALF:
        raise ValueError(f"selected_stage2_n_half mismatch: arg={selected_stage2_n_half!r}, gate={gate_n_half!r}")

    late_chk = json.loads(fit_late_check_path.read_text(encoding="utf-8"))
    if late_chk.get("result") != "pass":
        raise ValueError(f"Refusing Stage 2 fit: fit late.py check did not pass ({late_chk.get('result')!r})")

    n = len(rows_fit)
    if n == 0 or len(y_fit_wrong) != n:
        raise ValueError(f"N_fit row/label mismatch: rows={n}, y={len(y_fit_wrong)}")

    data = score_mod.table(rows_fit)
    data["H"] = H_fit
    group_arr = np.array([str(r["group"]) for r in rows_fit])
    valid_arr = np.array([1 if r["value"] is not None else 0 for r in rows_fit], dtype=int)
    y_arr = np.array([1.0 if (v == 0 or int(yw) != 0) else 0.0 for v, yw in zip(valid_arr.tolist(), y_fit_wrong)], dtype=float)

    fit_obj = score_mod.Fit(data, y_arr, group_arr, valid_arr)
    states_joined = bool(fit_obj.choice["O+T+H"] != fit_obj.choice["O+T"])

    pkl_bytes = pickle.dumps(fit_obj)
    out_pkl_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_pkl_path, "xb") as fh:
        fh.write(pkl_bytes)
    weights_sha = hashlib.sha256(pkl_bytes).hexdigest()

    meta = {
        "schema_version": "1.0",
        "record_type": "g1_v6_5_frozen_fit_manifest",
        "selected_stage2_n_half": int(selected_stage2_n_half),
        "n_fit": int(n),
        "n_valid": int(valid_arr.sum()),
        "n_wrong": int(y_arr.sum()),
        "p_wrong": round(float(y_arr.mean()), 6),
        "states_joined": states_joined,
        "choice": fit_obj.choice,
        "weights_sha256": weights_sha,
        "score_py_sha256": score_py_sha256,
        "fit_answers_sha256": loaded_hashes["answers_sha256"],
        "fit_states_sha256": loaded_hashes["states_sha256"],
        "fit_states_meta_sha256": loaded_hashes["states_meta_sha256"],
        "fit_keys_sha256": loaded_hashes["keys_sha256"],
        "split_sha256": loaded_hashes["split_sha256"],
        "questions_sha256": loaded_hashes["questions_sha256"],
        "prompt_sha256": loaded_hashes["prompt_sha256"],
        "tokenizer_sha256": loaded_hashes["tokenizer_sha256"],
        "seal_json_sha256": loaded_hashes["seal_json_sha256"],
        "fit_late_check_sha256": sha256_file(fit_late_check_path),
        "stage1_gate_sha256": sha256_file(stage1_gate_path),
    }
    out_meta_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_meta_path, "xb") as fh:
        fh.write((json.dumps(meta, indent=2, ensure_ascii=True) + "\n").encode("ascii"))

    if not states_joined and out_early_stop_verdict_path is not None:
        es_verdict = ev.make_early_stop_verdict(meta)
        out_early_stop_verdict_path.parent.mkdir(parents=True, exist_ok=True)
        with open(out_early_stop_verdict_path, "xb") as fh:
            fh.write((json.dumps(es_verdict, indent=2, ensure_ascii=True) + "\n").encode("ascii"))

    return meta


def run_stage2_score(
    score_mod: Any,
    score_py_sha256: str,
    frozen_fit_pkl_path: pathlib.Path,
    frozen_fit_meta_path: pathlib.Path,
    rows_judge: list[dict[str, Any]],
    H_judge: Any,
    *,
    judge_late_check_path: pathlib.Path,
    loaded_hashes: dict[str, str],
    out_scores_jsonl: pathlib.Path,
    out_binding_json: pathlib.Path,
) -> dict[str, Any]:
    """Stage 2 blind scoring driver (zero judge keys touched): score N_judge and write bound unlabeled scores."""
    import numpy as np

    meta = json.loads(frozen_fit_meta_path.read_text(encoding="utf-8"))
    if meta.get("states_joined") is not True:
        raise ValueError("Refusing stage2-score: states_joined is false (early-stop verdict already applies)")
    if meta.get("score_py_sha256") != score_py_sha256:
        raise ValueError("score_py_sha256 mismatch against frozen_fit_meta")

    # Carry over 75a72ac2c run.py::loaded() fixed-hash invariant across fit and judge
    for k in ("seal_json_sha256", "split_sha256", "questions_sha256", "prompt_sha256", "tokenizer_sha256"):
        if meta.get(k) != loaded_hashes.get(k):
            raise ValueError(f"Fixed artifact hash changed since frozen fit ({k}): fit={meta.get(k)!r} != judge={loaded_hashes.get(k)!r}")

    actual_w_sha = sha256_file(frozen_fit_pkl_path)
    if actual_w_sha != meta.get("weights_sha256"):
        raise ValueError(f"frozen_fit.pkl sha256 mismatch: {actual_w_sha} != {meta.get('weights_sha256')}")

    late_chk = json.loads(judge_late_check_path.read_text(encoding="utf-8"))
    if late_chk.get("result") != "pass":
        raise ValueError(f"Refusing stage2-score: judge late.py check did not pass ({late_chk.get('result')!r})")

    n = len(rows_judge)
    if n == 0:
        raise ValueError("Cannot score 0 N_judge rows")

    fit_obj = pickle.loads(frozen_fit_pkl_path.read_bytes())
    data = score_mod.table(rows_judge)
    data["H"] = H_judge
    group_arr = np.array([str(r["group"]) for r in rows_judge])
    valid_arr = np.array([1 if r["value"] is not None else 0 for r in rows_judge], dtype=int)

    preds = fit_obj.predict(data, group_arr, valid_arr)

    # Assert exact raw_log_probability direction (-data['O'][:, 0] on valid rows)
    ok_mask = valid_arr == 1
    if int(ok_mask.sum()) > 0:
        expected_lp = -data["O"][ok_mask, 0]
        got_lp = preds["log-probability"][ok_mask]
        if float(np.max(np.abs(got_lp - expected_lp))) > 1e-12:
            raise ValueError("raw_log_probability direction check failed: != -data['O'][:, 0]")

    lines_out: list[str] = []
    for i, r in enumerate(rows_judge):
        v = bool(valid_arr[i] == 1)
        rec = {
            "id": r["id"],
            "group": str(r["group"]),
            "valid": v,
            "value": None if not v else str(r["value"]),
            "scores": {
                "O+T+H": float(preds["O+T+H"][i]),
                "O+T": float(preds["O+T"][i]),
                "O": float(preds["O"][i]),
                "O+T, no extras": float(preds["O+T, no extras"][i]),
                "raw_log_probability": float(preds["log-probability"][i]),
            },
        }
        lines_out.append(json.dumps(rec, ensure_ascii=True))

    scores_bytes = ("\n".join(lines_out) + "\n").encode("ascii")
    out_scores_jsonl.parent.mkdir(parents=True, exist_ok=True)
    with open(out_scores_jsonl, "xb") as fh:
        fh.write(scores_bytes)

    binding = {
        "schema_version": "1.0",
        "record_type": "g1_v6_5_stage2_binding_sidecar",
        "selected_stage2_n_half": int(meta["selected_stage2_n_half"]),
        "n_judge": int(n),
        "states_joined": True,
        "scores_sha256": hashlib.sha256(scores_bytes).hexdigest(),
        "weights_sha256": actual_w_sha,
        "judge_answers_sha256": loaded_hashes["answers_sha256"],
        "judge_states_sha256": loaded_hashes["states_sha256"],
        "judge_states_meta_sha256": loaded_hashes["states_meta_sha256"],
        "split_sha256": loaded_hashes["split_sha256"],
        "questions_sha256": loaded_hashes["questions_sha256"],
        "prompt_sha256": loaded_hashes["prompt_sha256"],
        "tokenizer_sha256": loaded_hashes["tokenizer_sha256"],
        "seal_json_sha256": loaded_hashes["seal_json_sha256"],
        "judge_late_check_sha256": sha256_file(judge_late_check_path),
        "score_py_sha256": score_py_sha256,
    }
    out_binding_json.parent.mkdir(parents=True, exist_ok=True)
    with open(out_binding_json, "xb") as fh:
        fh.write((json.dumps(binding, indent=2, ensure_ascii=True) + "\n").encode("ascii"))
    return binding


def _add_production_reader_args(p: argparse.ArgumentParser, *, require_keys: bool) -> None:
    # No --bundle-json, no --h-npy, no free-text --part, no duplicate hash-only path options.
    # --seal-sha256 anchors seal-v6.json directly to the host's posted seal hash at every invocation.
    p.add_argument("--score-py", type=pathlib.Path, required=True)
    p.add_argument("--seal-json", type=pathlib.Path, required=True)
    p.add_argument("--seal-sha256", type=str, required=True, help="Host's posted sha256 of seal-v6.json")
    p.add_argument("--answers-jsonl", type=pathlib.Path, required=True)
    p.add_argument("--states-bin", type=pathlib.Path, required=True)
    p.add_argument("--states-meta-json", type=pathlib.Path, required=True)
    p.add_argument("--questions-jsonl", type=pathlib.Path, required=True)
    p.add_argument("--split-jsonl", type=pathlib.Path, required=True)
    p.add_argument("--prompt-json", type=pathlib.Path, required=True)
    p.add_argument("--tokenizer-json", type=pathlib.Path, required=True)
    if require_keys:
        p.add_argument("--keys-jsonl", type=pathlib.Path, required=True)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="G1 v6.5 Fit drivers calling pinned score.py::Fit (3d42f802)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p1 = sub.add_parser("stage1-cv5", help="Balanced 5-fold CV over sealed screen-folds.json (part='screen', train=320)")
    _add_production_reader_args(p1, require_keys=True)
    p1.add_argument("--screen-folds-json", type=pathlib.Path, required=True)
    p1.add_argument("--out-items-jsonl", type=pathlib.Path, required=True)
    p1.add_argument("--out-learning-curve-json", type=pathlib.Path, required=True)

    p2f = sub.add_parser("stage2-fit", help="Single locked score.py::Fit on N_fit (part='fit')")
    _add_production_reader_args(p2f, require_keys=True)
    p2f.add_argument("--stage1-gate-json", type=pathlib.Path, required=True)
    p2f.add_argument("--fit-late-check-json", type=pathlib.Path, required=True)
    p2f.add_argument("--out-pkl", type=pathlib.Path, required=True)
    p2f.add_argument("--out-meta-json", type=pathlib.Path, required=True)
    p2f.add_argument("--out-early-stop-verdict-json", type=pathlib.Path, default=None)

    p2s = sub.add_parser("stage2-score", help="Blindly score N_judge with frozen fit (part='judge', zero judge keys)")
    _add_production_reader_args(p2s, require_keys=False)
    p2s.add_argument("--frozen-fit-pkl", type=pathlib.Path, required=True)
    p2s.add_argument("--frozen-fit-meta-json", type=pathlib.Path, required=True)
    p2s.add_argument("--judge-late-check-json", type=pathlib.Path, required=True)
    p2s.add_argument("--out-scores-jsonl", type=pathlib.Path, required=True)
    p2s.add_argument("--out-binding-json", type=pathlib.Path, required=True)

    args = ap.parse_args(argv)
    score_mod = load_pinned_score_module(args.score_py)
    score_sha = sha256_file(args.score_py)

    if args.cmd == "stage1-cv5":
        seal, _seal_hashes = verify_seal_v6(
            args.seal_json,
            expected_seal_sha256=args.seal_sha256,
            questions_jsonl=args.questions_jsonl,
            split_jsonl=args.split_jsonl,
            prompt_json=args.prompt_json,
            tokenizer_json=args.tokenizer_json,
            keys_jsonl=args.keys_jsonl,
            expected_keys_name="keys-screen.jsonl",
            screen_folds_json=args.screen_folds_json,
        )
        rows, H, y_wrong = load_reader_split(
            score_mod,
            answers_jsonl=args.answers_jsonl,
            states_bin=args.states_bin,
            states_meta_json=args.states_meta_json,
            questions_jsonl=args.questions_jsonl,
            split_jsonl=args.split_jsonl,
            part_name="screen",
            prompt_json=args.prompt_json,
            tokenizer_json=args.tokenizer_json,
            keys_jsonl=args.keys_jsonl,
        )
        assert y_wrong is not None
        folds, sf_sha = load_and_verify_screen_folds(args.screen_folds_json, seal, rows)
        items, diag = run_stage1_cv5(
            score_mod, rows, H, y_wrong, folds,
            expected_n_train_per_fold=SEALED_TRAIN_PER_FOLD,
            screen_folds_sha256=sf_sha,
        )
        args.out_items_jsonl.parent.mkdir(parents=True, exist_ok=True)
        with open(args.out_items_jsonl, "xb") as fh:
            fh.write(("\n".join(json.dumps(x, ensure_ascii=True) for x in items) + "\n").encode("ascii"))
        args.out_learning_curve_json.parent.mkdir(parents=True, exist_ok=True)
        with open(args.out_learning_curve_json, "xb") as fh:
            fh.write((json.dumps(diag, indent=2, ensure_ascii=True) + "\n").encode("ascii"))
        return 0

    if args.cmd == "stage2-fit":
        s1_gate = json.loads(args.stage1_gate_json.read_text(encoding="utf-8"))
        n_half = (s1_gate.get("price") or {}).get("selected_stage2_n_half")
        if isinstance(n_half, bool) or not isinstance(n_half, int) or n_half not in VALID_STAGE2_N_HALF:
            raise ValueError(f"Stage 1 gate missing valid selected_stage2_n_half: {n_half!r}")
        _seal, seal_hashes = verify_seal_v6(
            args.seal_json,
            expected_seal_sha256=args.seal_sha256,
            questions_jsonl=args.questions_jsonl,
            split_jsonl=args.split_jsonl,
            prompt_json=args.prompt_json,
            tokenizer_json=args.tokenizer_json,
            expected_split_name=f"split-{n_half}.jsonl",
            keys_jsonl=args.keys_jsonl,
            expected_keys_name=f"keys-fit-{n_half}.jsonl",
        )
        rows, H, y_wrong = load_reader_split(
            score_mod,
            answers_jsonl=args.answers_jsonl,
            states_bin=args.states_bin,
            states_meta_json=args.states_meta_json,
            questions_jsonl=args.questions_jsonl,
            split_jsonl=args.split_jsonl,
            part_name="fit",
            prompt_json=args.prompt_json,
            tokenizer_json=args.tokenizer_json,
            keys_jsonl=args.keys_jsonl,
        )
        assert y_wrong is not None
        if len(rows) != n_half:
            raise ValueError(f"Loaded fit rows ({len(rows)}) != selected_stage2_n_half ({n_half})")
        loaded_hashes = {
            **seal_hashes,
            "answers_sha256": sha256_file(args.answers_jsonl),
            "states_sha256": sha256_file(args.states_bin),
            "states_meta_sha256": sha256_file(args.states_meta_json),
        }
        run_stage2_fit(
            score_mod,
            score_sha,
            rows,
            H,
            y_wrong,
            selected_stage2_n_half=n_half,
            stage1_gate_path=args.stage1_gate_json,
            fit_late_check_path=args.fit_late_check_json,
            loaded_hashes=loaded_hashes,
            out_pkl_path=args.out_pkl,
            out_meta_path=args.out_meta_json,
            out_early_stop_verdict_path=args.out_early_stop_verdict_json,
        )
        return 0

    meta = json.loads(args.frozen_fit_meta_json.read_text(encoding="utf-8"))
    n_half = meta.get("selected_stage2_n_half")
    if isinstance(n_half, bool) or not isinstance(n_half, int) or n_half not in VALID_STAGE2_N_HALF:
        raise ValueError(f"frozen_fit_meta missing valid selected_stage2_n_half: {n_half!r}")
    _seal, seal_hashes = verify_seal_v6(
        args.seal_json,
        expected_seal_sha256=args.seal_sha256,
        questions_jsonl=args.questions_jsonl,
        split_jsonl=args.split_jsonl,
        prompt_json=args.prompt_json,
        tokenizer_json=args.tokenizer_json,
        expected_split_name=f"split-{n_half}.jsonl",
    )
    rows, H, _ = load_reader_split(
        score_mod,
        answers_jsonl=args.answers_jsonl,
        states_bin=args.states_bin,
        states_meta_json=args.states_meta_json,
        questions_jsonl=args.questions_jsonl,
        split_jsonl=args.split_jsonl,
        part_name="judge",
        prompt_json=args.prompt_json,
        tokenizer_json=args.tokenizer_json,
        keys_jsonl=None,
    )
    if len(rows) != n_half:
        raise ValueError(f"Loaded judge rows ({len(rows)}) != selected_stage2_n_half ({n_half})")
    loaded_hashes = {
        **seal_hashes,
        "answers_sha256": sha256_file(args.answers_jsonl),
        "states_sha256": sha256_file(args.states_bin),
        "states_meta_sha256": sha256_file(args.states_meta_json),
    }
    run_stage2_score(
        score_mod,
        score_sha,
        args.frozen_fit_pkl,
        args.frozen_fit_meta_json,
        rows,
        H,
        judge_late_check_path=args.judge_late_check_json,
        loaded_hashes=loaded_hashes,
        out_scores_jsonl=args.out_scores_jsonl,
        out_binding_json=args.out_binding_json,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
