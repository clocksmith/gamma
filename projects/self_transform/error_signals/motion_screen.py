#!/usr/bin/env python3
"""Preregistered development screen for G1: recurrent-pass residual motion on v16 states.

Tests ONE frozen internal scalar across Inkling's three looped passes (visits 18, 30, 42):
    m = log((||u_42 - u_30||_2 + 1e-6) / (||u_30 - u_18||_2 + 1e-6))
where u_v = h_v / ||h_v||_2, against three strong rivals (raw_margin, three_pass_probe_conf,
ordinary) using identical 20-fold nested leave-job-out cross-validation and strict pre-test
ceiling and leave-one-job-out stability gates.

Zero model runs, zero network access, aggregates-only output (never writes raw states).
Uses explicit `require()` checks raising ValueError (never `assert`, safe under `python -O`).

Usage:
    python3 motion_screen.py SELF_TRANSFORM_FOLDER SAMPLES_F32 [--out REPORT.json]
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import math
import platform
import re
import time
from hashlib import sha256
from pathlib import Path
from typing import Any, Callable
from zipfile import ZipFile

import numpy as np
import sklearn
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GroupKFold
from sklearn.preprocessing import StandardScaler

EPS_MOTION = 1e-6
EXPECTED_SAMPLES_BYTES = 55_296_000  # 500 * 2 * 6 * 2304 * 4
EXPECTED_TOTAL_ROWS = 500
EXPECTED_NONREPEAT_REQUESTS = 480
EXPECTED_ROW_NBYTES = 110_592  # 2 * 6 * 2304 * 4
EXPECTED_DECISIONS = 960
EXPECTED_JOBS = 20
EXPECTED_ERRORS = 117
EXPECTED_RAW_MARGIN_K240 = 97
FEEDBACK_TURN_CUTOFF = 16  # feedback labels exist strictly for turns 0..15

ORDINARY_STRENGTHS = (1e-4, 1e-3, 1e-2, 1e-1, 1.0)
PROBE_STRENGTHS = (1e-7, 1e-6, 1e-5, 1e-4, 1e-3)
RIVAL_NAMES = ("raw_margin", "three_pass_probe_conf", "ordinary")
RIVAL_TIE_PRIORITY = {"ordinary": 3, "three_pass_probe_conf": 2, "raw_margin": 1}
MIN_LEAD_K240 = 6
SHARES = (0.10, 0.25, 0.50)

WORD_RE = re.compile(r"\S+")
SENT_RE = re.compile(r"[.!?]+")


def require(cond: bool, msg: str) -> None:
    """Fail-closed integrity check that cannot be stripped by `python -O`."""
    if not cond:
        raise ValueError(msg)


def _sigmoid(x: float) -> float:
    if x >= 0.0:
        z = math.exp(-x)
        return 1.0 / (1.0 + z)
    z = math.exp(x)
    return z / (1.0 + z)


def _logloss(p: np.ndarray, y: np.ndarray) -> float:
    pc = np.clip(np.asarray(p, dtype=np.float64), 1e-6, 1.0 - 1e-6)
    yb = np.asarray(y, dtype=np.bool_)
    return float(-np.mean(np.where(yb, np.log(pc), np.log(1.0 - pc))))


def _logit(p: np.ndarray) -> np.ndarray:
    pc = np.clip(np.asarray(p, dtype=np.float64), 1e-6, 1.0 - 1e-6)
    return np.log(pc / (1.0 - pc))


def top_k_mask(score: np.ndarray, k: int) -> np.ndarray:
    """Deterministic top-K review mask using stable descending argsort."""
    arr = np.asarray(score, dtype=np.float64)
    require(arr.ndim == 1 and len(arr) > 0, "score must be a non-empty 1D array")
    require(bool(np.all(np.isfinite(arr))), "score contains non-finite values")
    require(0 <= k <= len(arr), f"invalid review budget k={k} for n={len(arr)}")
    out = np.zeros(len(arr), dtype=np.bool_)
    if k > 0:
        idx = np.argsort(-arr, kind="stable")[:k]
        out[idx] = True
    return out


def compute_auc(score: np.ndarray, wrong: np.ndarray) -> float:
    arr = np.asarray(score, dtype=np.float64)
    yb = np.asarray(wrong, dtype=np.bool_)
    pos, neg = arr[yb], arr[~yb]
    require(len(pos) > 0 and len(neg) > 0, "AUC requires both positive and negative labels")
    return float((pos[:, None] > neg).mean() + 0.5 * (pos[:, None] == neg).mean())


def metrics_at_k(score: np.ndarray, wrong: np.ndarray, k: int) -> dict[str, int]:
    yb = np.asarray(wrong, dtype=np.bool_)
    r = top_k_mask(score, k)
    return {
        "k": int(k),
        "catches": int((r & yb).sum()),
        "missed": int((~r & yb).sum()),
        "false_alarms": int((r & ~yb).sum()),
    }


def overlap_stats(cand_score: np.ndarray, rival_score: np.ndarray, wrong: np.ndarray, k: int) -> dict[str, int]:
    """Exact paired review-set overlap O_set, shared error catches O_err, and unique gains/losses."""
    yb = np.asarray(wrong, dtype=np.bool_)
    rc = top_k_mask(cand_score, k)
    rr = top_k_mask(rival_score, k)
    catches_c = int((rc & yb).sum())
    catches_r = int((rr & yb).sum())
    o_set = int((rc & rr).sum())
    o_err = int((rc & rr & yb).sum())
    u_new = int((rc & ~rr & yb).sum())
    u_lost = int((~rc & rr & yb).sum())
    require(catches_c - catches_r == u_new - u_lost, "overlap lead identity violated")
    require(o_err <= min(catches_c, catches_r, o_set), "O_err bound violated")
    return {
        "k": int(k),
        "O_set": o_set,
        "O_err": o_err,
        "unique_new_catches": u_new,
        "unique_lost_catches": u_lost,
        "net_lead": catches_c - catches_r,
    }


def compute_motion_scalar(states_3pass: np.ndarray) -> np.ndarray:
    """Compute single frozen recurrent-pass motion scalar m for visits [18, 30, 42].

    Args:
        states_3pass: array of shape (N, 3, D) corresponding to visits (18, 30, 42).
    """
    h = np.asarray(states_3pass, dtype=np.float64)
    require(h.ndim == 3 and h.shape[1] == 3 and h.shape[0] > 0 and h.shape[2] > 0, "states_3pass must have shape (N, 3, D)")
    require(bool(np.all(np.isfinite(h))), "states_3pass contains NaN or Inf")
    norms = np.linalg.norm(h, axis=-1, keepdims=True)
    require(bool(np.all(np.isfinite(norms))) and bool(np.all(norms > 0.0)), "states_3pass contains zero or non-finite norm")
    u = h / norms
    d_23 = np.linalg.norm(u[:, 2, :] - u[:, 1, :], axis=-1)
    d_12 = np.linalg.norm(u[:, 1, :] - u[:, 0, :], axis=-1)
    m = np.log((d_23 + EPS_MOTION) / (d_12 + EPS_MOTION))
    require(bool(np.all(np.isfinite(m))), "computed motion scalar contains non-finite values")
    return m


def extract_surface_stats(text: str) -> list[float]:
    """Deterministic 8-feature surface text summary."""
    require(isinstance(text, str), "request text must be a string")
    n_chars = len(text)
    words = WORD_RE.findall(text)
    n_words = len(words)
    n_sents = len(SENT_RE.findall(text))
    n_digits = sum(1 for ch in text if ch.isdigit())
    n_upper = sum(1 for ch in text if ch.isupper())
    n_punct = sum(1 for ch in text if (not ch.isalnum()) and (not ch.isspace()))
    has_q = 1.0 if "?" in text else 0.0
    mean_wlen = (sum(len(w) for w in words) / n_words) if n_words > 0 else 0.0
    return [
        float(n_chars),
        float(n_words),
        float(n_sents),
        float(n_digits),
        float(n_upper) / max(1, n_chars),
        float(n_punct),
        has_q,
        float(mean_wlen),
    ]


def build_ordinary_numeric_features(requests: list[dict[str, Any]]) -> tuple[np.ndarray, np.ndarray, list[str]]:
    """Build strictly leak-free ordinary numeric features (31 cols), saved_states conf_plain (6 cols), and texts.

    Decision time is defined strictly as AFTER both field predictions for request i and BEFORE feedback.
    Same-job prior feedback features use ONLY prior turns s < min(t, 16) with non-null `feedback_label`
    (never `truth` / evaluation-only grades). Both fields (k=0, k=1) of request i receive identical
    pre-request history counts.
    """
    # Per-job strictly prior history state (updated only after emitting request i features, and only for turn < 16)
    hist: dict[str, dict[str, Any]] = {}
    ordinary_rows: list[list[float]] = []
    plain_rows: list[list[float]] = []
    texts_out: list[str] = []

    last_turn_seen_by_job: dict[str, int] = {}
    for req in requests:
        turn = int(req["turn"])
        job = str(req["job"])
        text = str(req["text"])
        fields = req["fields"]
        require(len(fields) == 2, "each request must have exactly 2 fields")
        if job in last_turn_seen_by_job:
            require(turn > last_turn_seen_by_job[job], f"non-increasing turn order for job {job}")
        last_turn_seen_by_job[job] = turn

        fb_label = req.get("feedback_label")
        require((fb_label is not None) == (turn < FEEDBACK_TURN_CUTOFF),
                f"feedback_label presence mismatch at job={job} turn={turn}")

        h = hist.setdefault(job, {
            "n": 0,
            "err_field": [0, 0],
            "err_any": 0,
            "pos_field": [0, 0],
            "chosen_pos_field": [0, 0],
            "last_err_field": [0.0, 0.0],
            "last_err_any": 0.0,
        })

        scores_pair = []
        chosen_pair = []
        for k in (0, 1):
            sc = fields[k]["scores"]
            require(len(sc) == 2 and all(isinstance(v, (int, float)) and math.isfinite(v) for v in sc),
                    "invalid field scores")
            no_k, yes_k = float(sc[0]), float(sc[1])
            gap_k = yes_k - no_k
            chosen_k = str(fields[k]["chosen"])
            require(chosen_k in ("0", "1"), "invalid chosen label")
            require((gap_k > 0.0) == (chosen_k == "1"), "gap sign disagrees with chosen field")
            scores_pair.append((no_k, yes_k, gap_k))
            chosen_pair.append(chosen_k)

        surf = extract_surface_stats(text)
        n_fb = float(h["n"])
        for k in (0, 1):
            other = 1 - k
            no_k, yes_k, gap_k = scores_pair[k]
            no_o, yes_o, gap_o = scores_pair[other]
            abs_g = abs(gap_k)
            abs_o = abs(gap_o)
            sig_g = _sigmoid(abs_g)
            sig_o = _sigmoid(abs_o)

            own_feats = [abs_g, sig_g, max(no_k, yes_k), float(gap_k > 0.0), no_k, yes_k]
            partner_feats = [abs_o, sig_o, max(no_o, yes_o), float(gap_o > 0.0), abs_g - abs_o]
            turn_feats = [float(k), float(turn), float(math.log1p(turn))]
            prior_feats = [
                n_fb,
                float(h["err_field"][k]),
                (h["err_field"][k] + 0.5) / (n_fb + 1.0),
                float(h["err_any"]),
                (h["err_any"] + 0.5) / (n_fb + 1.0),
                (h["pos_field"][k] + 0.5) / (n_fb + 1.0),
                (h["chosen_pos_field"][k] + 0.5) / (n_fb + 1.0),
                float(h["last_err_field"][k]),
                float(h["last_err_any"]),
            ]
            ordinary_rows.append(own_feats + partner_feats + turn_feats + prior_feats + surf)
            # saved_states.py exact `plain` 6 columns
            plain_rows.append([abs_g, sig_g, max(no_k, yes_k), float(gap_k > 0.0), float(turn), float(math.log1p(turn))])
            texts_out.append(text)

        # Update prior history strictly AFTER emitting request features, and strictly for turn < 16
        if turn < FEEDBACK_TURN_CUTOFF and fb_label is not None:
            require(isinstance(fb_label, str) and len(fb_label) == 2 and set(fb_label) <= {"0", "1"},
                    f"malformed feedback_label {fb_label!r}")
            e0 = int(fb_label[0] != chosen_pair[0])
            e1 = int(fb_label[1] != chosen_pair[1])
            e_any = int(e0 or e1)
            h["n"] += 1
            h["err_field"][0] += e0
            h["err_field"][1] += e1
            h["err_any"] += e_any
            h["pos_field"][0] += int(fb_label[0] == "1")
            h["pos_field"][1] += int(fb_label[1] == "1")
            h["chosen_pos_field"][0] += int(chosen_pair[0] == "1")
            h["chosen_pos_field"][1] += int(chosen_pair[1] == "1")
            h["last_err_field"] = [float(e0), float(e1)]
            h["last_err_any"] = float(e_any)

    ord_arr = np.asarray(ordinary_rows, dtype=np.float64)
    plain_arr = np.asarray(plain_rows, dtype=np.float64)
    require(bool(np.all(np.isfinite(ord_arr))), "ordinary numeric features contain non-finite values")
    require(bool(np.all(np.isfinite(plain_arr))), "plain confidence features contain non-finite values")
    return ord_arr, plain_arr, texts_out


def _fit_logreg_proba(x_tr: np.ndarray, y_tr: np.ndarray, x_va: np.ndarray, c: float) -> np.ndarray:
    yb = np.asarray(y_tr, dtype=np.int64)
    if yb.min() == yb.max():
        return np.full(len(x_va), float(yb[0]), dtype=np.float64)
    clf = LogisticRegression(C=c, max_iter=5000)
    clf.fit(x_tr, yb)
    proba = clf.predict_proba(x_va)[:, 1]
    require(bool(np.all(np.isfinite(proba))), "logistic regression returned non-finite probabilities")
    return proba


def _transform_ordinary_fold(
    num_tr: np.ndarray,
    texts_tr: list[str],
    num_va: np.ndarray,
    texts_va: list[str],
    motion_tr: np.ndarray | None = None,
    motion_va: np.ndarray | None = None,
) -> tuple[np.ndarray, np.ndarray]:
    """Fit TF-IDF -> TruncatedSVD -> StandardScaler strictly on training rows ONLY."""
    svd_tr = np.empty((len(num_tr), 0), dtype=np.float64)
    svd_va = np.empty((len(num_va), 0), dtype=np.float64)
    vec = TfidfVectorizer(lowercase=True, ngram_range=(1, 2), min_df=2, max_features=300, sublinear_tf=True)
    try:
        tf_tr = vec.fit_transform(texts_tr)
    except ValueError:
        tf_tr = None
    if tf_tr is not None and tf_tr.shape[1] >= 2 and tf_tr.shape[0] >= 2:
        n_comp = min(8, tf_tr.shape[1] - 1, tf_tr.shape[0] - 1)
        if n_comp >= 1:
            svd = TruncatedSVD(n_components=n_comp, random_state=0)
            svd_tr = svd.fit_transform(tf_tr)
            svd_va = svd.transform(vec.transform(texts_va))

    parts_tr = [num_tr, svd_tr]
    parts_va = [num_va, svd_va]
    if motion_tr is not None:
        require(motion_va is not None, "motion_va required when motion_tr is supplied")
        parts_tr.append(motion_tr[:, None])
        parts_va.append(motion_va[:, None])

    x_tr = np.hstack(parts_tr)
    x_va = np.hstack(parts_va)
    scaler = StandardScaler()
    return scaler.fit_transform(x_tr), scaler.transform(x_va)


def nested_cv_ordinary(
    num_x: np.ndarray,
    texts: list[str],
    y: np.ndarray,
    groups: np.ndarray,
    *,
    motion: np.ndarray | None = None,
    outer_folds: int = 20,
    inner_folds: int = 5,
    strengths: tuple[float, ...] = ORDINARY_STRENGTHS,
) -> np.ndarray:
    """20-fold nested LJO-CV with strictly fold-local TF-IDF, SVD, StandardScaler, and C selection."""
    yb = np.asarray(y, dtype=np.bool_)
    n_groups = len(set(groups.tolist()))
    require(n_groups >= 2, "at least 2 distinct jobs required for grouped CV")
    oof = np.empty(len(yb), dtype=np.float64)
    outer = GroupKFold(n_splits=min(outer_folds, n_groups))

    for tr_idx, te_idx in outer.split(num_x, yb, groups):
        tr_groups = groups[tr_idx]
        n_inner = min(inner_folds, len(set(tr_groups.tolist())))
        inner_splits = list(GroupKFold(n_splits=n_inner).split(num_x[tr_idx], yb[tr_idx], tr_groups))
        # Pre-transform each inner fold strictly on inner-train only (identical across all C values)
        inner_mats = []
        for ia, ib in inner_splits:
            g_ia, g_ib = tr_idx[ia], tr_idx[ib]
            x_ia, x_ib = _transform_ordinary_fold(
                num_x[g_ia], [texts[j] for j in g_ia],
                num_x[g_ib], [texts[j] for j in g_ib],
                motion[g_ia] if motion is not None else None,
                motion[g_ib] if motion is not None else None,
            )
            inner_mats.append((ia, ib, x_ia, x_ib))

        best_c = strengths[0]
        best_loss = float("inf")
        y_tr_outer = yb[tr_idx]
        for c in strengths:
            p_inner = np.empty(len(tr_idx), dtype=np.float64)
            for ia, ib, x_ia, x_ib in inner_mats:
                p_inner[ib] = _fit_logreg_proba(x_ia, y_tr_outer[ia], x_ib, c)
            lv = _logloss(p_inner, y_tr_outer)
            if lv < best_loss:
                best_loss = lv
                best_c = c

        x_tr_s, x_te_s = _transform_ordinary_fold(
            num_x[tr_idx], [texts[j] for j in tr_idx],
            num_x[te_idx], [texts[j] for j in te_idx],
            motion[tr_idx] if motion is not None else None,
            motion[te_idx] if motion is not None else None,
        )
        oof[te_idx] = _fit_logreg_proba(x_tr_s, y_tr_outer, x_te_s, best_c)
    return oof


def _transform_probe_fold(
    unit_states_tr: np.ndarray,
    vote_tr: np.ndarray,
    unit_states_va: np.ndarray,
    vote_va: np.ndarray,
) -> tuple[np.ndarray, np.ndarray]:
    """Fold-local centering + vote orientation + StandardScaler (zero leakage across jobs)."""
    mu = unit_states_tr.mean(axis=0, keepdims=True)
    c_tr = unit_states_tr - mu
    c_va = unit_states_va - mu
    x_tr = np.hstack([c_tr, c_tr * vote_tr])
    x_va = np.hstack([c_va, c_va * vote_va])
    scaler = StandardScaler()
    return scaler.fit_transform(x_tr), scaler.transform(x_va)


def nested_cv_numeric_only(
    x: np.ndarray,
    y: np.ndarray,
    groups: np.ndarray,
    *,
    outer_folds: int = 20,
    inner_folds: int = 5,
    strengths: tuple[float, ...] = ORDINARY_STRENGTHS,
) -> np.ndarray:
    """Nested LJO-CV for fixed numeric matrix (fold-local StandardScaler + C selection)."""
    yb = np.asarray(y, dtype=np.bool_)
    n_groups = len(set(groups.tolist()))
    oof = np.empty(len(yb), dtype=np.float64)
    outer = GroupKFold(n_splits=min(outer_folds, n_groups))

    for tr_idx, te_idx in outer.split(x, yb, groups):
        tr_groups = groups[tr_idx]
        n_inner = min(inner_folds, len(set(tr_groups.tolist())))
        inner_splits = list(GroupKFold(n_splits=n_inner).split(x[tr_idx], yb[tr_idx], tr_groups))
        inner_mats = []
        for ia, ib in inner_splits:
            g_ia, g_ib = tr_idx[ia], tr_idx[ib]
            sc = StandardScaler()
            inner_mats.append((ia, ib, sc.fit_transform(x[g_ia]), sc.transform(x[g_ib])))

        best_c = strengths[0]
        best_loss = float("inf")
        y_tr_outer = yb[tr_idx]
        for c in strengths:
            p_inner = np.empty(len(tr_idx), dtype=np.float64)
            for ia, ib, x_ia, x_ib in inner_mats:
                p_inner[ib] = _fit_logreg_proba(x_ia, y_tr_outer[ia], x_ib, c)
            lv = _logloss(p_inner, y_tr_outer)
            if lv < best_loss:
                best_loss = lv
                best_c = c

        sc_out = StandardScaler()
        oof[te_idx] = _fit_logreg_proba(sc_out.fit_transform(x[tr_idx]), y_tr_outer, sc_out.transform(x[te_idx]), best_c)
    return oof


def nested_cv_three_pass_probe_conf(
    states_3pass: np.ndarray,
    plain_conf: np.ndarray,
    vote: np.ndarray,
    y: np.ndarray,
    groups: np.ndarray,
    *,
    outer_folds: int = 20,
    inner_folds: int = 5,
) -> np.ndarray:
    """`three_pass_probe_conf` rival: fold-locally centered 3-pass probe + plain confidence, equal logit weight."""
    h = np.asarray(states_3pass, dtype=np.float64)
    require(h.ndim == 3 and h.shape[1] == 3, "states_3pass must have shape (N, 3, D)")
    norms = np.linalg.norm(h, axis=-1, keepdims=True)
    require(bool(np.all(np.isfinite(norms))) and bool(np.all(norms > 0.0)), "zero or non-finite state norm")
    unit_concat = (h / norms).reshape(h.shape[0], -1)

    p_conf = nested_cv_numeric_only(
        plain_conf, y, groups, outer_folds=outer_folds, inner_folds=inner_folds, strengths=ORDINARY_STRENGTHS
    )

    yb = np.asarray(y, dtype=np.bool_)
    n_groups = len(set(groups.tolist()))
    p_probe = np.empty(len(yb), dtype=np.float64)
    outer = GroupKFold(n_splits=min(outer_folds, n_groups))

    for tr_idx, te_idx in outer.split(unit_concat, yb, groups):
        tr_groups = groups[tr_idx]
        n_inner = min(inner_folds, len(set(tr_groups.tolist())))
        inner_splits = list(GroupKFold(n_splits=n_inner).split(unit_concat[tr_idx], yb[tr_idx], tr_groups))
        inner_mats = []
        for ia, ib in inner_splits:
            g_ia, g_ib = tr_idx[ia], tr_idx[ib]
            x_ia, x_ib = _transform_probe_fold(unit_concat[g_ia], vote[g_ia], unit_concat[g_ib], vote[g_ib])
            inner_mats.append((ia, ib, x_ia, x_ib))

        best_c = PROBE_STRENGTHS[0]
        best_loss = float("inf")
        y_tr_outer = yb[tr_idx]
        for c in PROBE_STRENGTHS:
            p_inner = np.empty(len(tr_idx), dtype=np.float64)
            for ia, ib, x_ia, x_ib in inner_mats:
                p_inner[ib] = _fit_logreg_proba(x_ia, y_tr_outer[ia], x_ib, c)
            lv = _logloss(p_inner, y_tr_outer)
            if lv < best_loss:
                best_loss = lv
                best_c = c

        x_tr_s, x_te_s = _transform_probe_fold(unit_concat[tr_idx], vote[tr_idx], unit_concat[te_idx], vote[te_idx])
        p_probe[te_idx] = _fit_logreg_proba(x_tr_s, y_tr_outer, x_te_s, best_c)

    return _logit(p_conf) + _logit(p_probe)


def select_best_rival(rival_scores: dict[str, np.ndarray], wrong: np.ndarray, k25: int) -> tuple[str, int, float]:
    """Select best rival maximizing K=25% catches; tie-break: higher AUC, then ordinary > probe_conf > raw_margin."""
    def rank_key(name: str) -> tuple[int, float, int]:
        sc = rival_scores[name]
        return (metrics_at_k(sc, wrong, k25)["catches"], compute_auc(sc, wrong), RIVAL_TIE_PRIORITY[name])

    best_name = max(RIVAL_NAMES, key=rank_key)
    return best_name, metrics_at_k(rival_scores[best_name], wrong, k25)["catches"], compute_auc(rival_scores[best_name], wrong)


def evaluate_verdict(
    rival_scores: dict[str, np.ndarray],
    candidate_score: np.ndarray | None,
    wrong: np.ndarray,
    jobs: np.ndarray,
    *,
    min_lead: int = MIN_LEAD_K240,
) -> dict[str, Any]:
    """Evaluate pre-test ceiling gate, primary K=25% lead, and LJO-228 per-job recomputed-best-rival rule."""
    yb = np.asarray(wrong, dtype=np.bool_)
    n = len(yb)
    total_errors = int(yb.sum())
    k25 = round(0.25 * n)
    ceiling_stop_threshold = total_errors - min_lead  # 117 - 6 = 111 on v16

    methods_summary: dict[str, Any] = {}
    for name in RIVAL_NAMES:
        sc = rival_scores[name]
        methods_summary[name] = {
            "auc": round(compute_auc(sc, yb), 6),
            "by_share": {f"{int(round(s * 100))}%": metrics_at_k(sc, yb, round(s * n)) for s in SHARES},
        }

    best_rival_name, best_rival_k25, best_rival_auc = select_best_rival(rival_scores, yb, k25)
    ceiling_hit = best_rival_k25 > ceiling_stop_threshold

    if ceiling_hit:
        require(candidate_score is None, "candidate must not be scored when pre-test ceiling gate stops")
        return {
            "status": "STOP_CEILING_BEFORE_TEST",
            "candidate_evaluated": False,
            "n_decisions": n,
            "n_jobs": len(set(jobs.tolist())),
            "total_errors": total_errors,
            "k25": k25,
            "ceiling_stop_threshold": ceiling_stop_threshold,
            "best_rival": {"name": best_rival_name, "catches_k25": best_rival_k25, "auc": round(best_rival_auc, 6)},
            "methods": methods_summary,
            "overlap_k25": None,
            "ljo_drop_check": None,
        }

    require(candidate_score is not None, "candidate_score required when ceiling gate passes")
    methods_summary["ordinary_plus_motion"] = {
        "auc": round(compute_auc(candidate_score, yb), 6),
        "by_share": {f"{int(round(s * 100))}%": metrics_at_k(candidate_score, yb, round(s * n)) for s in SHARES},
    }
    cand_k25 = methods_summary["ordinary_plus_motion"]["by_share"]["25%"]["catches"]
    primary_lead = cand_k25 - best_rival_k25
    primary_pass = primary_lead >= min_lead

    overlap_vs_rivals = {
        rname: overlap_stats(candidate_score, rival_scores[rname], yb, k25) for rname in RIVAL_NAMES
    }

    # LJO-228 job-deletion check: drop each job j, rerank remaining OOF scores at K_drop=round(0.25*n_rem),
    # recompute strongest rival on EACH dropped job, require candidate > best_rival_drop_j for ALL jobs!
    unique_jobs = sorted(set(jobs.tolist()))
    per_job_ljo: dict[str, Any] = {}
    all_ljo_positive = True
    for j in unique_jobs:
        keep = jobs != j
        n_rem = int(keep.sum())
        k_drop = round(0.25 * n_rem)
        yb_rem = yb[keep]
        cand_drop = metrics_at_k(candidate_score[keep], yb_rem, k_drop)["catches"]
        rival_drops = {rname: metrics_at_k(rival_scores[rname][keep], yb_rem, k_drop)["catches"] for rname in RIVAL_NAMES}
        best_rival_drop_catches = max(rival_drops.values())
        best_rival_drop_names = [rname for rname in RIVAL_NAMES if rival_drops[rname] == best_rival_drop_catches]
        lead_vs_best_drop = cand_drop - best_rival_drop_catches
        if lead_vs_best_drop <= 0:
            all_ljo_positive = False
        per_job_ljo[str(j)] = {
            "n_remaining": n_rem,
            "k_drop": k_drop,
            "candidate_catches": cand_drop,
            "rival_catches": rival_drops,
            "best_rival_drop_catches": best_rival_drop_catches,
            "best_rival_drop_names": best_rival_drop_names,
            "lead_vs_best_drop_rival": lead_vs_best_drop,
            "leads_vs_each_rival": {rname: cand_drop - rival_drops[rname] for rname in RIVAL_NAMES},
        }

    passed = primary_pass and all_ljo_positive
    return {
        "status": "PASS_EARNS_FRESH_DESIGN" if passed else "FAIL_RETIRED",
        "candidate_evaluated": True,
        "n_decisions": n,
        "n_jobs": len(unique_jobs),
        "total_errors": total_errors,
        "k25": k25,
        "ceiling_stop_threshold": ceiling_stop_threshold,
        "best_rival": {"name": best_rival_name, "catches_k25": best_rival_k25, "auc": round(best_rival_auc, 6)},
        "candidate_k25": cand_k25,
        "primary_lead_k25": primary_lead,
        "primary_pass": primary_pass,
        "ljo_all_jobs_positive": all_ljo_positive,
        "ljo_min_lead_vs_best_drop_rival": min(v["lead_vs_best_drop_rival"] for v in per_job_ljo.values()),
        "methods": methods_summary,
        "overlap_k25": overlap_vs_rivals,
        "ljo_drop_check": per_job_ljo,
    }


def run_screen(
    requests: list[dict[str, Any]],
    wrong: np.ndarray,
    states_3pass: np.ndarray,
    *,
    outer_folds: int = 20,
    inner_folds: int = 5,
    min_lead: int = MIN_LEAD_K240,
    verify_v16_counts: bool = False,
    on_candidate_start: Callable[[], None] | None = None,
) -> dict[str, Any]:
    """Run the full preregistered screen (rivals first -> ceiling gate -> optional candidate)."""
    t0 = time.perf_counter()
    ord_num, plain_conf, texts = build_ordinary_numeric_features(requests)
    jobs = np.array([str(req["job"]) for req in requests for _ in (0, 1)])
    yb = np.asarray(wrong, dtype=np.bool_)
    require(len(yb) == len(ord_num) == len(states_3pass), "row count mismatch across features, labels, and states")

    # Compute raw_margin and validate v16 reproduction counts if in production mode
    raw_margin = -ord_num[:, 0]  # -abs(gap_k)
    k25 = round(0.25 * len(yb))
    if verify_v16_counts:
        require(len(yb) == EXPECTED_DECISIONS, f"expected {EXPECTED_DECISIONS} decisions, got {len(yb)}")
        require(len(set(jobs.tolist())) == EXPECTED_JOBS, f"expected {EXPECTED_JOBS} jobs, got {len(set(jobs.tolist()))}")
        require(int(yb.sum()) == EXPECTED_ERRORS, f"expected {EXPECTED_ERRORS} errors, got {int(yb.sum())}")
        raw_k240 = metrics_at_k(raw_margin, yb, k25)["catches"]
        require(raw_k240 == EXPECTED_RAW_MARGIN_K240,
                f"raw_margin K=240 catches={raw_k240} != expected {EXPECTED_RAW_MARGIN_K240}")

    # Validate motion scalar upfront (fail closed on bad/zero/NaN states even before rival CV)
    motion = compute_motion_scalar(states_3pass)
    vote = np.where(plain_conf[:, 3] > 0.0, 1.0, -1.0)[:, None]

    # Step 1: Score all 3 rivals FIRST
    t_rivals = time.perf_counter()
    probe_conf_score = nested_cv_three_pass_probe_conf(
        states_3pass, plain_conf, vote, yb, jobs, outer_folds=outer_folds, inner_folds=inner_folds
    )
    ordinary_score = nested_cv_ordinary(
        ord_num, texts, yb, jobs, motion=None, outer_folds=outer_folds, inner_folds=inner_folds
    )
    rival_scores = {
        "raw_margin": raw_margin,
        "three_pass_probe_conf": probe_conf_score,
        "ordinary": ordinary_score,
    }
    rivals_sec = time.perf_counter() - t_rivals

    # Step 2: Pre-test ceiling gate BEFORE fitting or scoring candidate
    _, best_rival_k25, _ = select_best_rival(rival_scores, yb, k25)
    ceiling_stop_threshold = int(yb.sum()) - min_lead
    candidate_score: np.ndarray | None = None
    cand_sec = 0.0
    if best_rival_k25 <= ceiling_stop_threshold:
        if on_candidate_start is not None:
            on_candidate_start()
        t_cand = time.perf_counter()
        candidate_score = nested_cv_ordinary(
            ord_num, texts, yb, jobs, motion=motion, outer_folds=outer_folds, inner_folds=inner_folds
        )
        cand_sec = time.perf_counter() - t_cand

    verdict = evaluate_verdict(rival_scores, candidate_score, yb, jobs, min_lead=min_lead)
    verdict["timing_seconds"] = {
        "rivals_cv": round(rivals_sec, 3),
        "candidate_cv": round(cand_sec, 3),
        "total": round(time.perf_counter() - t0, 3),
    }
    verdict["versions"] = {
        "python": platform.python_version(),
        "numpy": np.__version__,
        "sklearn": sklearn.__version__,
    }
    return verdict


def _load_chronology_order(self_transform_root: Path) -> list[tuple[int, str, str]]:
    chron_path = self_transform_root / "inkling_warp_v16/chronology.py"
    require(chron_path.is_file(), f"missing chronology.py at {chron_path}")
    spec = importlib.util.spec_from_file_location("_v16_chronology", chron_path)
    require(spec is not None and spec.loader is not None, "unable to load chronology.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    stream = list(mod.order())
    require(len(stream) == EXPECTED_NONREPEAT_REQUESTS, f"expected 480 stream items, got {len(stream)}")
    return stream


def load_v16_dataset(
    self_transform_root: Path,
    samples_path: Path,
) -> tuple[list[dict[str, Any]], np.ndarray, np.ndarray, dict[str, str]]:
    """Fail-closed loader & full cryptographic integrity verification for v16 consultation recording."""
    zip_path = self_transform_root / "inkling_warp_v16/resident/direct-history.zip"
    items_path = self_transform_root / "inkling_warp_v16/receipts/open/author/items.json"
    grades_path = self_transform_root / "local_selection/grades.jsonl"
    for p, label in ((zip_path, "direct-history.zip"), (items_path, "items.json"), (grades_path, "grades.jsonl"), (samples_path, "samples.f32")):
        require(p.is_file(), f"missing required input {label}: {p}")

    zip_bytes = zip_path.read_bytes()
    samples_bytes = samples_path.read_bytes()
    items_bytes = items_path.read_bytes()
    grades_bytes = grades_path.read_bytes()

    require(len(samples_bytes) == EXPECTED_SAMPLES_BYTES,
            f"samples.f32 length {len(samples_bytes)} != expected {EXPECTED_SAMPLES_BYTES}")

    with ZipFile(zip_path) as zf:
        events_bytes = zf.read("events.jsonl")
        checks_lines = set(zf.read("checks.sha256").decode("utf-8").splitlines())

    events_sha = sha256(events_bytes).hexdigest()
    samples_sha = sha256(samples_bytes).hexdigest()
    require(f"{events_sha}  events.jsonl" in checks_lines, "events.jsonl SHA-256 not verified in checks.sha256")
    require(f"{samples_sha}  samples.f32" in checks_lines, "samples.f32 SHA-256 not verified in checks.sha256")

    data = np.frombuffer(samples_bytes, dtype="<f4").reshape(EXPECTED_TOTAL_ROWS, 2, 6, 2304)
    events = [json.loads(line) for line in events_bytes.decode("utf-8").splitlines() if line.strip()]
    all_pred = [e for e in events if e.get("event") == "predicted"]
    all_fb = [e for e in events if e.get("event") == "feedback"]
    require(len(all_pred) == EXPECTED_TOTAL_ROWS, f"expected 500 predicted events, got {len(all_pred)}")
    require(len(all_fb) == EXPECTED_TOTAL_ROWS, f"expected 500 feedback events, got {len(all_fb)}")

    require(len(all_pred) == len(all_fb) == len(data), "row count mismatch among predicted, feedback, and samples")
    for i, (x, f_ev, row) in enumerate(zip(all_pred, all_fb, data)):
        require(row.nbytes == EXPECTED_ROW_NBYTES, f"unexpected row nbytes {row.nbytes}")
        require(x.get("offset") == i * EXPECTED_ROW_NBYTES, f"row {i} offset mismatch: {x.get('offset')}")
        require(sha256(row.tobytes()).hexdigest() == x.get("tag"), f"row {i} SHA-256 tag mismatch")
        expected_seq = (i if i < EXPECTED_NONREPEAT_REQUESTS else i - 160, i >= EXPECTED_NONREPEAT_REQUESTS)
        require((x.get("i"), x.get("repeat")) == expected_seq, f"predicted row {i} sequence mismatch")
        require((f_ev.get("i"), f_ev.get("repeat")) == expected_seq, f"feedback row {i} sequence mismatch")

    said = all_pred[:EXPECTED_NONREPEAT_REQUESTS]
    told = all_fb[:EXPECTED_NONREPEAT_REQUESTS]
    states_nonrepeat = data[:EXPECTED_NONREPEAT_REQUESTS]

    stream = _load_chronology_order(self_transform_root)
    items_raw = json.loads(items_bytes.decode("utf-8"))
    require(isinstance(items_raw, list) and len(items_raw) == EXPECTED_NONREPEAT_REQUESTS, "items.json must have 480 items")
    items_by_id = {str(it["id"]): it for it in items_raw}
    require(len(items_by_id) == EXPECTED_NONREPEAT_REQUESTS, "duplicate ids in items.json")

    truth: dict[str, str] = {}
    for line in grades_bytes.decode("utf-8").splitlines():
        if not line.strip():
            continue
        g = json.loads(line)
        gid = str(g["id"])
        require(gid not in truth, f"duplicate id {gid!r} in grades.jsonl")
        truth[gid] = str(g["truth"])

    requests: list[dict[str, Any]] = []
    wrong_list: list[bool] = []
    states_3pass_list: list[np.ndarray] = []

    require(len(stream) == len(said) == len(told), "non-repeat stream length mismatch")
    for i, ((turn, job, rid), s, f_ev) in enumerate(zip(stream, said, told)):
        require(rid in items_by_id, f"missing rid {rid} in items.json")
        item = items_by_id[rid]
        require(item["job"] == job and s.get("job") == job, f"job alignment mismatch at i={i}, rid={rid}")
        fields = s.get("fields")
        require(isinstance(fields, list) and len(fields) == 2, f"malformed fields at i={i}, rid={rid}")
        fb_label = f_ev.get("label")
        require((fb_label is not None) == (turn < FEEDBACK_TURN_CUTOFF),
                f"feedback label nullness mismatch at turn={turn}, rid={rid}")
        if turn < FEEDBACK_TURN_CUTOFF:
            eval_label = str(fb_label)
        else:
            require(rid in truth, f"missing truth grade for turn={turn}, rid={rid}")
            eval_label = truth[rid]
        require(len(eval_label) == 2 and set(eval_label) <= {"0", "1"}, f"invalid label {eval_label!r} for {rid}")

        requests.append({
            "turn": turn,
            "job": job,
            "rid": rid,
            "text": str(item["text"]),
            "fields": s["fields"],
            "feedback_label": fb_label,
        })
        for k in (0, 1):
            chosen = str(s["fields"][k]["chosen"])
            wrong_list.append(eval_label[k] != chosen)
            # Visit order [6, 18, 30, 42, 48, final] -> visits 18, 30, 42 are indices [1, 2, 3]
            states_3pass_list.append(states_nonrepeat[i, k, [1, 2, 3], :])

    digests = {
        "direct_history_zip_sha256": sha256(zip_bytes).hexdigest(),
        "events_jsonl_sha256": events_sha,
        "samples_f32_sha256": samples_sha,
        "items_json_sha256": sha256(items_bytes).hexdigest(),
        "grades_jsonl_sha256": sha256(grades_bytes).hexdigest(),
    }
    return requests, np.asarray(wrong_list, dtype=np.bool_), np.asarray(states_3pass_list, dtype=np.float32), digests


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("self_transform_folder", type=Path, help="Path to projects/self_transform")
    parser.add_argument("samples_f32", type=Path, help="Path to samples.f32 (55,296,000 bytes)")
    parser.add_argument("--out", type=Path, default=None, help="Optional JSON output path (aggregates only)")
    args = parser.parse_args(argv)

    requests, wrong, states_3pass, digests = load_v16_dataset(args.self_transform_folder, args.samples_f32)
    report = run_screen(requests, wrong, states_3pass, verify_v16_counts=True)
    report["input_sha256"] = digests
    payload = json.dumps(report, indent=2, sort_keys=True) + "\n"
    if args.out is not None:
        args.out.write_text(payload, encoding="utf-8")
    print(payload, end="")


if __name__ == "__main__":
    main()
