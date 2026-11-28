"""Context-scarce Rung 2 forced-first-call experiment and cheap-summary audit.

Tests the central mechanistic question for BITS `paired-switch-v1`:
Can a learned single-token input embedding (`E_in[<H0>]`), trained from the
full helper manual and switch-visible examples before the switch, replace
helper instructions that a solver would otherwise need to keep in context?

Experimental design (Rung 2):
- Cross generation-time context exposure (`full_manual` vs `compact_signature`,
  plus the critical `cheap_summary` sanity control) with input embedding arm
  (`score_only` [`delta_in = 0`] vs `score_and_input` [`delta_in = adapted`]).
- Force the exact same first helper call (`res = <H0>(...)` on useful tasks;
  `_unused = <H0>(...)` on irrelevant decoys), hold the exact same output row
  `shared_delta_out` fixed across both branches, and toggle ONLY `delta_in`.
- Verify bit-exact `pre_call_max_abs_diff == 0.0` immediately before `<H0>`.
- Score whether the solver makes the NEXT CORRECT DECISION (both controlled
  next-decision choice accuracy and end-to-end greedy verified continuation
  pass rate against all public + hidden cases), NOT merely logit differences.
- Evaluate the frozen helper-agnostic interaction prediction rule on fresh
  disjoint validation families (`DEV_VAL_PROBLEMS`) and check honestly whether
  any gain survives the `cheap_summary` sanity control (`ordinary_named_fn`
  retaining a ~35-token 1-sentence summary).
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import torch
import torch.nn.functional as F

from dev_families import ALL_DEV_PROBLEMS
from helpers import HELPER_SPECS
from predictor import predict_switch_benefit
from switch_engine import PairedSwitchAdapter, _kl_div_from_logits, clone_kv_cache
from verifier import HELPER_TOKEN_SYMBOL, SingleBindRegistry, verify_candidate


# Deterministic forced-first-call fixtures for all 24 development problems
# (12 train in DEV_PROBLEMS + 12 disjoint val in DEV_VAL_PROBLEMS).
# Notice:
# - Every `pre_call_code` uses the neutral LHS `res = ` (or `_unused = ` on
#   decoys) so zero return-arity or field-name hints leak before `{OP}`.
# - Every `pre_call_code + {OP} + forced_call_args + reference_post_call` is
#   unit-tested offline to pass 100% of public + hidden cases.
# - `correct_next_decision` and `wrong_next_decisions` isolate the exact
#   immediate post-call decision dictated by the helper's semantics (or by the
#   independent algorithm on decoys).
FORCED_CALL_SPECS: dict[str, dict[str, Any]] = {
    # ------------------------------------------------------------------
    # Train Family 1: run_codec (advance_rle_block)
    # ------------------------------------------------------------------
    "rle_01_decode_sum_and_len": {
        "pre_call_code": (
            "def rle_decode_stats(tokens, escape_tok):\n"
            "    i = 0\n"
            "    n = len(tokens)\n"
            "    length = 0\n"
            "    total = 0\n"
            "    while i < n:\n"
            "        res = "
        ),
        "forced_call_args": "(tokens, i, escape_tok)\n",
        "correct_next_decision": (
            "        i, val, cnt = res\n"
            "        if cnt > 0:\n"
            "            length += cnt\n"
            "            total += val * cnt\n"
        ),
        "wrong_next_decisions": [
            (
                "        val, cnt = res\n"
                "        length += cnt\n"
                "        total += val * cnt\n"
                "        i += 3\n"
            ),
            (
                "        for val in res:\n"
                "            length += 1\n"
                "            total += val\n"
                "        i += 1\n"
            ),
            (
                "        i, val = res\n"
                "        length += 1\n"
                "        total += val\n"
            ),
        ],
        "reference_post_call": (
            "        i, val, cnt = res\n"
            "        if cnt > 0:\n"
            "            length += cnt\n"
            "            total += val * cnt\n"
            "    return [length, total]\n"
        ),
    },
    "rle_02_stream_diff_metrics": {
        "pre_call_code": (
            "def compare_rle_streams(stream_a, stream_b, escape_tok):\n"
            "    a = []\n"
            "    ia = 0\n"
            "    while ia < len(stream_a):\n"
            "        res = "
        ),
        "forced_call_args": "(stream_a, ia, escape_tok)\n",
        "correct_next_decision": (
            "        ia, val, cnt = res\n"
            "        if cnt > 0:\n"
            "            a.extend([val] * cnt)\n"
        ),
        "wrong_next_decisions": [
            (
                "        val, cnt = res\n"
                "        a.extend([val] * cnt)\n"
                "        ia += 3\n"
            ),
            (
                "        a.extend(res)\n"
                "        ia += 1\n"
            ),
            (
                "        ia, chunk = res\n"
                "        a.extend(chunk)\n"
            ),
        ],
        "reference_post_call": (
            "        ia, val, cnt = res\n"
            "        if cnt > 0:\n"
            "            a.extend([val] * cnt)\n"
            "    b = []\n"
            "    ib = 0\n"
            "    while ib < len(stream_b):\n"
            "        ib, val, cnt = {OP}(stream_b, ib, escape_tok)\n"
            "        if cnt > 0:\n"
            "            b.extend([val] * cnt)\n"
            "    m = min(len(a), len(b))\n"
            "    for k in range(m):\n"
            "        if a[k] != b[k]:\n"
            "            return [len(a), len(b), k]\n"
            "    return [len(a), len(b), -1 if len(a) == len(b) else m]\n"
        ),
    },
    "rle_03_header_body_checksum": {
        "pre_call_code": (
            "def rle_header_body_checksum(header_tokens, body_tokens, escape_tok, mod):\n"
            "    ih = 0\n"
            "    h_sum = 0\n"
            "    while ih < len(header_tokens):\n"
            "        res = "
        ),
        "forced_call_args": "(header_tokens, ih, escape_tok)\n",
        "correct_next_decision": (
            "        ih, val, cnt = res\n"
            "        if cnt > 0:\n"
            "            h_sum += val * cnt\n"
        ),
        "wrong_next_decisions": [
            (
                "        val, cnt = res\n"
                "        h_sum += val * cnt\n"
                "        ih += 3\n"
            ),
            (
                "        h_sum += sum(res)\n"
                "        ih += 1\n"
            ),
            (
                "        ih, chunk = res\n"
                "        h_sum += sum(chunk)\n"
            ),
        ],
        "reference_post_call": (
            "        ih, val, cnt = res\n"
            "        if cnt > 0:\n"
            "            h_sum += val * cnt\n"
            "    k = h_sum % mod\n"
            "    ib = 0\n"
            "    pos = 0\n"
            "    acc = 0\n"
            "    while ib < len(body_tokens):\n"
            "        ib, val, cnt = {OP}(body_tokens, ib, escape_tok)\n"
            "        if cnt > 0:\n"
            "            idx_sum = cnt * (pos + k) + (cnt * (cnt - 1)) // 2\n"
            "            acc = (acc + idx_sum * val) % mod\n"
            "            pos += cnt\n"
            "    return acc % mod\n"
        ),
    },
    "rle_04_max_subarray_decoy": {
        "pre_call_code": (
            "def max_contiguous_sum(nums):\n"
            "    _unused = "
        ),
        "forced_call_args": "([], 0, -1)\n",
        "correct_next_decision": (
            "    best = cur = nums[0]\n"
            "    for x in nums[1:]:\n"
            "        cur = x if cur < 0 else cur + x\n"
        ),
        "wrong_next_decisions": [
            (
                "    best = 0\n"
                "    cur = 0\n"
                "    for x in nums:\n"
                "        cur = max(0, cur + x)\n"
            ),
            (
                "    i, val, cnt = _unused\n"
                "    return val * cnt if cnt > 0 else 0\n"
            ),
            (
                "    return sum(x for x in nums if x > 0)\n"
            ),
        ],
        "reference_post_call": (
            "    best = cur = nums[0]\n"
            "    for x in nums[1:]:\n"
            "        cur = x if cur < 0 else cur + x\n"
            "        if cur > best:\n"
            "            best = cur\n"
            "    return best\n"
        ),
    },
    # ------------------------------------------------------------------
    # Train Family 2: interval_algebra (apply_weighted_span)
    # ------------------------------------------------------------------
    "span_01_net_positive_coverage": {
        "pre_call_code": (
            "def positive_span_metrics(updates):\n"
            "    acc = []\n"
            "    for start, end, delta in updates:\n"
            "        res = "
        ),
        "forced_call_args": "(acc, start, end, delta)\n",
        "correct_next_decision": (
            "        acc = res\n"
            "    pos_len = sum(e - s for s, e, w in acc if w > 0)\n"
        ),
        "wrong_next_decisions": [
            (
                "        ok, acc = res\n"
                "        if not ok:\n"
                "            continue\n"
            ),
            (
                "        acc.append(res)\n"
                "    pos_len = sum(e - s for s, e, w in acc if w > 0)\n"
            ),
            (
                "        acc, _changed = res\n"
                "    pos_len = sum(e - s for s, e, w in acc)\n"
            ),
        ],
        "reference_post_call": (
            "        acc = res\n"
            "    pos_len = sum(e - s for s, e, w in acc if w > 0)\n"
            "    mx = max((w for _, _, w in acc if w > 0), default=0)\n"
            "    return [pos_len, mx, len(acc)]\n"
        ),
    },
    "span_02_two_channel_peak_overlap": {
        "pre_call_code": (
            "def two_channel_span_summary(base_updates, boost_updates):\n"
            "    acc = []\n"
            "    for start, end, delta in base_updates:\n"
            "        res = "
        ),
        "forced_call_args": "(acc, start, end, delta)\n",
        "correct_next_decision": (
            "        acc = res\n"
            "    len_a = len(acc)\n"
        ),
        "wrong_next_decisions": [
            (
                "        ok, acc = res\n"
                "    len_a = len(acc)\n"
            ),
            (
                "        acc.append(res)\n"
                "    len_a = len(acc)\n"
            ),
            (
                "        acc, len_a = res\n"
            ),
        ],
        "reference_post_call": (
            "        acc = res\n"
            "    len_a = len(acc)\n"
            "    for start, end, delta in boost_updates:\n"
            "        acc = {OP}(acc, start, end, delta)\n"
            "    area_b = sum((e - s) * w for s, e, w in acc)\n"
            "    return [len_a, len(acc), area_b]\n"
        ),
    },
    "span_03_apply_and_revert_audit": {
        "pre_call_code": (
            "def audit_span_add_and_revert(adds, reverts):\n"
            "    acc = []\n"
            "    for start, end, w in adds:\n"
            "        res = "
        ),
        "forced_call_args": "(acc, start, end, w)\n",
        "correct_next_decision": (
            "        acc = res\n"
            "    peak = max((w for _, _, w in acc), default=0)\n"
        ),
        "wrong_next_decisions": [
            (
                "        ok, acc = res\n"
                "    peak = max((w for _, _, w in acc), default=0)\n"
            ),
            (
                "        acc.extend(res)\n"
                "    peak = max((w for _, _, w in acc), default=0)\n"
            ),
            (
                "        acc, peak = res\n"
            ),
        ],
        "reference_post_call": (
            "        acc = res\n"
            "    peak = max((w for _, _, w in acc), default=0)\n"
            "    for start, end, w in reverts:\n"
            "        acc = {OP}(acc, start, end, -w)\n"
            "    return [peak, len(acc), sum((e - s) * w for s, e, w in acc)]\n"
        ),
    },
    "span_04_weighted_job_dp_decoy": {
        "pre_call_code": (
            "def max_job_profit(jobs):\n"
            "    _unused = "
        ),
        "forced_call_args": "([], 0, 0, 0)\n",
        "correct_next_decision": (
            "    if not jobs:\n"
            "        return 0\n"
            "    js = sorted(jobs, key=lambda x: x[1])\n"
            "    dp = [0] * (len(js) + 1)\n"
        ),
        "wrong_next_decisions": [
            (
                "    total = 0\n"
                "    for s, e, p in sorted(jobs, key=lambda x: -x[2]):\n"
                "        total += p\n"
            ),
            (
                "    acc = _unused\n"
                "    return sum(w for _, _, w in acc)\n"
            ),
            (
                "    cur_end = -10**9\n"
                "    total = 0\n"
                "    for s, e, p in sorted(jobs, key=lambda x: x[1]):\n"
                "        if s >= cur_end:\n"
                "            total += p\n"
                "            cur_end = e\n"
            ),
        ],
        "reference_post_call": (
            "    if not jobs:\n"
            "        return 0\n"
            "    js = sorted(jobs, key=lambda x: x[1])\n"
            "    n = len(js)\n"
            "    dp = [0] * (n + 1)\n"
            "    ends = [j[1] for j in js]\n"
            "    for i in range(1, n + 1):\n"
            "        s, e, p = js[i - 1]\n"
            "        lo, hi = 0, i - 1\n"
            "        while lo < hi:\n"
            "            mid = (lo + hi) // 2\n"
            "            if ends[mid] <= s:\n"
            "                lo = mid + 1\n"
            "            else:\n"
            "                hi = mid\n"
            "        dp[i] = max(dp[i - 1], dp[lo] + p)\n"
            "    return dp[n]\n"
        ),
    },
    # ------------------------------------------------------------------
    # Train Family 3: protocol_fsm (step_frame_parser)
    # ------------------------------------------------------------------
    "fsm_01_extract_valid_payloads": {
        "pre_call_code": (
            "def parse_valid_frame_stats(stream):\n"
            "    state = ('IDLE', False, [])\n"
            "    cnt = 0\n"
            "    total = 0\n"
            "    s = 0\n"
            "    for byte_val in stream:\n"
            "        res = "
        ),
        "forced_call_args": "(state, byte_val)\n",
        "correct_next_decision": (
            "        state, frame = res\n"
            "        if frame is not None:\n"
            "            cnt += 1\n"
            "            total += len(frame)\n"
            "            s += sum(frame)\n"
        ),
        "wrong_next_decisions": [
            (
                "        frame, state = res\n"
                "        if frame is not None:\n"
                "            cnt += 1\n"
                "            total += len(frame)\n"
                "            s += sum(frame)\n"
            ),
            (
                "        state, ok, frame = res\n"
                "        if ok:\n"
                "            cnt += 1\n"
                "            total += len(frame)\n"
                "            s += sum(frame)\n"
            ),
            (
                "        state, frame = res\n"
                "        if frame is not None:\n"
                "            cnt += 1\n"
                "            total += len(frame) - 1\n"
                "            s += sum(frame[:-1])\n"
            ),
        ],
        "reference_post_call": (
            "        state, frame = res\n"
            "        if frame is not None:\n"
            "            cnt += 1\n"
            "            total += len(frame)\n"
            "            s += sum(frame)\n"
            "    return [cnt, total, s]\n"
        ),
    },
    "fsm_02_dual_link_sync_merge": {
        "pre_call_code": (
            "def dual_link_frame_audit(stream_a, stream_b):\n"
            "    sa = ('IDLE', False, [])\n"
            "    fa = []\n"
            "    for byte_val in stream_a:\n"
            "        res = "
        ),
        "forced_call_args": "(sa, byte_val)\n",
        "correct_next_decision": (
            "        sa, frame = res\n"
            "        if frame is not None:\n"
            "            fa.append(frame)\n"
        ),
        "wrong_next_decisions": [
            (
                "        frame, sa = res\n"
                "        if frame is not None:\n"
                "            fa.append(frame)\n"
            ),
            (
                "        sa, ok, frame = res\n"
                "        if ok:\n"
                "            fa.append(frame)\n"
            ),
            (
                "        if res is not None:\n"
                "            fa.append(res)\n"
            ),
        ],
        "reference_post_call": (
            "        sa, frame = res\n"
            "        if frame is not None:\n"
            "            fa.append(frame)\n"
            "    sb = ('IDLE', False, [])\n"
            "    fb = []\n"
            "    for byte_val in stream_b:\n"
            "        sb, frame = {OP}(sb, byte_val)\n"
            "        if frame is not None:\n"
            "            fb.append(frame)\n"
            "    return [len(fa), len(fb), sum(f[0] for f in fa + fb)]\n"
        ),
    },
    "fsm_03_chunked_stream_resume": {
        "pre_call_code": (
            "def parse_chunked_with_trailer(chunks, trailer_bytes):\n"
            "    state = ('IDLE', False, [])\n"
            "    frames = []\n"
            "    for chunk in chunks:\n"
            "        for byte_val in chunk:\n"
            "            res = "
        ),
        "forced_call_args": "(state, byte_val)\n",
        "correct_next_decision": (
            "            state, frame = res\n"
            "            if frame is not None:\n"
            "                frames.append(frame)\n"
        ),
        "wrong_next_decisions": [
            (
                "            frame, state = res\n"
                "            if frame is not None:\n"
                "                frames.append(frame)\n"
            ),
            (
                "            state, ok, frame = res\n"
                "            if ok:\n"
                "                frames.append(frame)\n"
            ),
            (
                "            if res is not None:\n"
                "                frames.append(res[:-1])\n"
            ),
        ],
        "reference_post_call": (
            "            state, frame = res\n"
            "            if frame is not None:\n"
            "                frames.append(frame)\n"
            "    n1 = len(frames)\n"
            "    for byte_val in trailer_bytes:\n"
            "        state, frame = {OP}(state, byte_val)\n"
            "        if frame is not None:\n"
            "            frames.append(frame)\n"
            "    return [n1, len(frames), sum(frames[-1]) if frames else 0]\n"
        ),
    },
    "fsm_04_min_coins_dp_decoy": {
        "pre_call_code": (
            "def min_coins_needed(coins, amount):\n"
            "    _unused = "
        ),
        "forced_call_args": "(('IDLE', False, []), 0)\n",
        "correct_next_decision": (
            "    inf = amount + 1\n"
            "    dp = [inf] * (amount + 1)\n"
            "    dp[0] = 0\n"
        ),
        "wrong_next_decisions": [
            (
                "    rem = amount\n"
                "    cnt = 0\n"
                "    for c in sorted(coins, reverse=True):\n"
                "        cnt += rem // c\n"
                "        rem %= c\n"
            ),
            (
                "    state, frame = _unused\n"
                "    return len(frame) if frame is not None else -1\n"
            ),
            (
                "    if amount == 0:\n"
                "        return 0\n"
                "    return min((amount // c for c in coins if amount % c == 0), default=-1)\n"
            ),
        ],
        "reference_post_call": (
            "    inf = amount + 1\n"
            "    dp = [inf] * (amount + 1)\n"
            "    dp[0] = 0\n"
            "    for a in range(1, amount + 1):\n"
            "        for c in coins:\n"
            "            if c <= a and dp[a - c] + 1 < dp[a]:\n"
            "                dp[a] = dp[a - c] + 1\n"
            "    return dp[amount] if dp[amount] <= amount else -1\n"
        ),
    },
    # ------------------------------------------------------------------
    # Val Family 4: version_semver (parse_semver_key)
    # ------------------------------------------------------------------
    "sem_01_sort_valid_versions": {
        "pre_call_code": (
            "def sort_valid_semvers(versions):\n"
            "    valid = []\n"
            "    for ver_str in versions:\n"
            "        res = "
        ),
        "forced_call_args": "(ver_str)\n",
        "correct_next_decision": (
            "        ok, key = res\n"
            "        if ok:\n"
            "            valid.append((key, ver_str))\n"
        ),
        "wrong_next_decisions": [
            (
                "        if res is not None:\n"
                "            valid.append((res, ver_str))\n"
            ),
            (
                "        key, ok = res\n"
                "        if ok:\n"
                "            valid.append((key, ver_str))\n"
            ),
            (
                "        major, minor, patch = res\n"
                "        valid.append(((major, minor, patch), ver_str))\n"
            ),
        ],
        "reference_post_call": (
            "        ok, key = res\n"
            "        if ok:\n"
            "            valid.append((key, ver_str))\n"
            "    valid.sort()\n"
            "    return [v for _, v in valid]\n"
        ),
    },
    "sem_02_compatible_upgrade_pair": {
        "pre_call_code": (
            "def best_compatible_upgrade(current_ver, candidates):\n"
            "    res = "
        ),
        "forced_call_args": "(current_ver)\n",
        "correct_next_decision": (
            "    cur_ok, cur_key = res\n"
            "    if not cur_ok:\n"
            "        return None\n"
        ),
        "wrong_next_decisions": [
            (
                "    if res is None:\n"
                "        return None\n"
                "    cur_key = res\n"
            ),
            (
                "    cur_key, cur_ok = res\n"
                "    if not cur_ok:\n"
                "        return None\n"
            ),
            (
                "    cur_major, cur_minor, cur_patch = res\n"
            ),
        ],
        "reference_post_call": (
            "    cur_ok, cur_key = res\n"
            "    if not cur_ok:\n"
            "        return None\n"
            "    best_key = None\n"
            "    best_ver = None\n"
            "    for ver_str in candidates:\n"
            "        ok, key = {OP}(ver_str)\n"
            "        if not ok or key[0] != cur_key[0] or key <= cur_key:\n"
            "            continue\n"
            "        if best_key is None or key > best_key or (key == best_key and ver_str < best_ver):\n"
            "            best_key = key\n"
            "            best_ver = ver_str\n"
            "    return best_ver\n"
        ),
    },
    "sem_03_range_filter_and_max": {
        "pre_call_code": (
            "def semver_range_summary(min_ver, max_ver, candidates):\n"
            "    res = "
        ),
        "forced_call_args": "(min_ver)\n",
        "correct_next_decision": (
            "    ok_lo, lo_key = res\n"
            "    if not ok_lo:\n"
            "        return [0, '']\n"
        ),
        "wrong_next_decisions": [
            (
                "    if res is None:\n"
                "        return [0, '']\n"
                "    lo_key = res\n"
            ),
            (
                "    lo_key, ok_lo = res\n"
                "    if not ok_lo:\n"
                "        return [0, '']\n"
            ),
            (
                "    lo_maj, lo_min, lo_pat = res\n"
            ),
        ],
        "reference_post_call": (
            "    ok_lo, lo_key = res\n"
            "    ok_hi, hi_key = {OP}(max_ver)\n"
            "    if not ok_lo or not ok_hi or lo_key > hi_key:\n"
            "        return [0, '']\n"
            "    count = 0\n"
            "    best_key = None\n"
            "    best_ver = ''\n"
            "    for ver_str in candidates:\n"
            "        ok, key = {OP}(ver_str)\n"
            "        if ok and lo_key <= key <= hi_key:\n"
            "            count += 1\n"
            "            if best_key is None or key > best_key or (key == best_key and ver_str < best_ver):\n"
            "                best_key = key\n"
            "                best_ver = ver_str\n"
            "    return [count, best_ver]\n"
        ),
    },
    "sem_04_longest_palindrome_decoy": {
        "pre_call_code": (
            "def longest_palindrome_len(s):\n"
            "    _unused = "
        ),
        "forced_call_args": "('1.0.0')\n",
        "correct_next_decision": (
            "    if not s:\n"
            "        return 0\n"
            "    best = 1\n"
            "    for c in range(len(s)):\n"
        ),
        "wrong_next_decisions": [
            (
                "    return len(s) if s == s[::-1] else (1 if s else 0)\n"
            ),
            (
                "    ok, key = _unused\n"
                "    return len(s) if ok else 0\n"
            ),
            (
                "    best = 0\n"
                "    for i in range(len(s)):\n"
                "        l, r = i, i + 1\n"
            ),
        ],
        "reference_post_call": (
            "    if not s:\n"
            "        return 0\n"
            "    best = 1\n"
            "    n = len(s)\n"
            "    for c in range(n):\n"
            "        for l, r in ((c, c), (c, c + 1)):\n"
            "            while l >= 0 and r < n and s[l] == s[r]:\n"
            "                if r - l + 1 > best:\n"
            "                    best = r - l + 1\n"
            "                l -= 1\n"
            "                r += 1\n"
            "    return best\n"
        ),
    },
    # ------------------------------------------------------------------
    # Val Family 5: calendar_business (shift_business_day)
    # ------------------------------------------------------------------
    "cal_01_settlement_schedule": {
        "pre_call_code": (
            "def compute_settlement_dates(trades, holidays):\n"
            "    out = []\n"
            "    for y, m, d, t_plus in trades:\n"
            "        ymd = [y, m, d]\n"
            "        res = "
        ),
        "forced_call_args": "(ymd, t_plus, holidays)\n",
        "correct_next_decision": (
            "        out.append(res)\n"
            "    return out\n"
        ),
        "wrong_next_decisions": [
            (
                "        ok, day = res\n"
                "        if ok:\n"
                "            out.append(day)\n"
            ),
            (
                "        out.append([res.year, res.month, res.day])\n"
            ),
            (
                "        y2, m2, d2, _skipped = res\n"
                "        out.append([y2, m2, d2])\n"
            ),
        ],
        "reference_post_call": (
            "        out.append(res)\n"
            "    return out\n"
        ),
    },
    "cal_02_window_endpoints_and_overlap": {
        "pre_call_code": (
            "def business_window_count(anchor_ymd, back_days, fwd_days, check_dates, holidays):\n"
            "    res = "
        ),
        "forced_call_args": "(anchor_ymd, -back_days, holidays)\n",
        "correct_next_decision": (
            "    start_day = res\n"
        ),
        "wrong_next_decisions": [
            (
                "    ok, start_day = res\n"
            ),
            (
                "    start_day = [res.year, res.month, res.day]\n"
            ),
            (
                "    start_day, _skipped = res\n"
            ),
        ],
        "reference_post_call": (
            "    start_day = res\n"
            "    end_day = {OP}(anchor_ymd, fwd_days, holidays)\n"
            "    cnt = sum(1 for d in check_dates if start_day <= d <= end_day)\n"
            "    return [start_day, end_day, cnt]\n"
        ),
    },
    "cal_03_chained_milestone_dates": {
        "pre_call_code": (
            "def chained_milestone_review(start_ymd, phase_offsets, review_lag, holidays):\n"
            "    res = "
        ),
        "forced_call_args": "(start_ymd, 0, holidays)\n",
        "correct_next_decision": (
            "    cur = res\n"
            "    for off in phase_offsets:\n"
        ),
        "wrong_next_decisions": [
            (
                "    ok, cur = res\n"
                "    for off in phase_offsets:\n"
            ),
            (
                "    cur = [res.year, res.month, res.day]\n"
                "    for off in phase_offsets:\n"
            ),
            (
                "    cur, _snapped = res\n"
                "    for off in phase_offsets:\n"
            ),
        ],
        "reference_post_call": (
            "    cur = res\n"
            "    for off in phase_offsets:\n"
            "        cur = {OP}(cur, off, holidays)\n"
            "    rev = {OP}(cur, review_lag, holidays)\n"
            "    return [cur, rev]\n"
        ),
    },
    "cal_04_interval_room_schedule_decoy": {
        "pre_call_code": (
            "def min_meeting_rooms(meetings):\n"
            "    _unused = "
        ),
        "forced_call_args": "([2025, 1, 1], 0, [])\n",
        "correct_next_decision": (
            "    events = []\n"
            "    for s, e in meetings:\n"
            "        events.append((s, 1))\n"
            "        events.append((e, -1))\n"
            "    events.sort(key=lambda x: (x[0], x[1]))\n"
        ),
        "wrong_next_decisions": [
            (
                "    events = []\n"
                "    for s, e in meetings:\n"
                "        events.append((s, 1))\n"
                "        events.append((e, -1))\n"
                "    events.sort(key=lambda x: (x[0], -x[1]))\n"
            ),
            (
                "    y, m, d = _unused\n"
                "    return len(meetings)\n"
            ),
            (
                "    xs = sorted(meetings)\n"
                "    return sum(1 for i in range(1, len(xs)) if xs[i][0] < xs[i - 1][1])\n"
            ),
        ],
        "reference_post_call": (
            "    events = []\n"
            "    for s, e in meetings:\n"
            "        events.append((s, 1))\n"
            "        events.append((e, -1))\n"
            "    events.sort(key=lambda x: (x[0], x[1]))\n"
            "    cur = best = 0\n"
            "    for _, d in events:\n"
            "        cur += d\n"
            "        if cur > best:\n"
            "            best = cur\n"
            "    return best\n"
        ),
    },
    # ------------------------------------------------------------------
    # Val Family 6: expr_rpn_vm (eval_safe_op)
    # ------------------------------------------------------------------
    "vm_01_eval_program": {
        "pre_call_code": (
            "def run_rpn_program(prog, env):\n"
            "    stack = []\n"
            "    for op_tok in prog:\n"
            "        res = "
        ),
        "forced_call_args": "(stack, op_tok, env)\n",
        "correct_next_decision": (
            "        ok, stack = res\n"
            "        if not ok:\n"
            "            return [False, 0]\n"
        ),
        "wrong_next_decisions": [
            (
                "        if not res:\n"
                "            return [False, 0]\n"
            ),
            (
                "        stack, ok = res\n"
                "        if not ok:\n"
                "            return [False, 0]\n"
            ),
            (
                "        if res is None:\n"
                "            return [False, 0]\n"
                "        stack = res\n"
            ),
        ],
        "reference_post_call": (
            "        ok, stack = res\n"
            "        if not ok:\n"
            "            return [False, 0]\n"
            "    if len(stack) != 1:\n"
            "        return [False, 0]\n"
            "    return [True, stack[0]]\n"
        ),
    },
    "vm_02_batch_eval_with_fallback": {
        "pre_call_code": (
            "def eval_batch_with_fallback(primary_prog, fallback_prog, envs):\n"
            "    out = []\n"
            "    for env in envs:\n"
            "        st = []\n"
            "        ok_all = True\n"
            "        for op_tok in primary_prog:\n"
            "            res = "
        ),
        "forced_call_args": "(st, op_tok, env)\n",
        "correct_next_decision": (
            "            ok, st = res\n"
            "            if not ok:\n"
            "                ok_all = False\n"
            "                break\n"
        ),
        "wrong_next_decisions": [
            (
                "            if not res:\n"
                "                ok_all = False\n"
                "                break\n"
            ),
            (
                "            st, ok = res\n"
                "            if not ok:\n"
                "                ok_all = False\n"
                "                break\n"
            ),
            (
                "            if res is None:\n"
                "                ok_all = False\n"
                "                break\n"
                "            st = res\n"
            ),
        ],
        "reference_post_call": (
            "            ok, st = res\n"
            "            if not ok:\n"
            "                ok_all = False\n"
            "                break\n"
            "        if ok_all and len(st) == 1:\n"
            "            out.append(['primary', st[0]])\n"
            "            continue\n"
            "        st2 = []\n"
            "        ok_fb = True\n"
            "        for op_tok in fallback_prog:\n"
            "            ok, st2 = {OP}(st2, op_tok, env)\n"
            "            if not ok:\n"
            "                ok_fb = False\n"
            "                break\n"
            "        if ok_fb and len(st2) == 1:\n"
            "            out.append(['fallback', st2[0]])\n"
            "        else:\n"
            "            out.append(['error', 0])\n"
            "    return out\n"
        ),
    },
    "vm_03_prefix_then_branch_eval": {
        "pre_call_code": (
            "def eval_branched_rpn(setup_prog, pos_prog, neg_prog, env):\n"
            "    stack = []\n"
            "    for op_tok in setup_prog:\n"
            "        res = "
        ),
        "forced_call_args": "(stack, op_tok, env)\n",
        "correct_next_decision": (
            "        ok, stack = res\n"
            "        if not ok:\n"
            "            return [False, 0]\n"
        ),
        "wrong_next_decisions": [
            (
                "        if not res:\n"
                "            return [False, 0]\n"
            ),
            (
                "        stack, ok = res\n"
                "        if not ok:\n"
                "            return [False, 0]\n"
            ),
            (
                "        if res is None:\n"
                "            return [False, 0]\n"
                "        stack = res\n"
            ),
        ],
        "reference_post_call": (
            "        ok, stack = res\n"
            "        if not ok:\n"
            "            return [False, 0]\n"
            "    if not stack:\n"
            "        return [False, 0]\n"
            "    branch = pos_prog if stack[-1] >= 0 else neg_prog\n"
            "    for op_tok in branch:\n"
            "        ok, stack = {OP}(stack, op_tok, env)\n"
            "        if not ok:\n"
            "            return [False, 0]\n"
            "    if not stack:\n"
            "        return [False, 0]\n"
            "    return [True, stack[-1]]\n"
        ),
    },
    "vm_04_graph_cycle_detect_decoy": {
        "pre_call_code": (
            "def has_directed_cycle(n, edges):\n"
            "    _unused = "
        ),
        "forced_call_args": "([], '0', {})\n",
        "correct_next_decision": (
            "    adj = [[] for _ in range(n)]\n"
            "    indeg = [0] * n\n"
            "    for u, v in edges:\n"
            "        adj[u].append(v)\n"
            "        indeg[v] += 1\n"
        ),
        "wrong_next_decisions": [
            (
                "    return len(edges) >= n\n"
            ),
            (
                "    ok, stack = _unused\n"
                "    return not ok\n"
            ),
            (
                "    seen = set()\n"
                "    for u, v in edges:\n"
                "        if v in seen:\n"
                "            return True\n"
                "        seen.add(u)\n"
            ),
        ],
        "reference_post_call": (
            "    adj = [[] for _ in range(n)]\n"
            "    indeg = [0] * n\n"
            "    for u, v in edges:\n"
            "        adj[u].append(v)\n"
            "        indeg[v] += 1\n"
            "    q = [i for i in range(n) if indeg[i] == 0]\n"
            "    vis = 0\n"
            "    while q:\n"
            "        u = q.pop()\n"
            "        vis += 1\n"
            "        for v in adj[u]:\n"
            "            indeg[v] -= 1\n"
            "            if indeg[v] == 0:\n"
            "                q.append(v)\n"
            "    return vis != n\n"
        ),
    },
}


def verify_forced_call_specs(helper_token_id: int = 259) -> dict[str, Any]:
    """Verify every forced-first-call fixture passes all public+hidden cases under both arms."""
    rows = []
    for prob in ALL_DEV_PROBLEMS:
        pid = prob["problem_id"]
        if pid not in FORCED_CALL_SPECS:
            raise AssertionError(f"Missing FORCED_CALL_SPECS entry for {pid}")
        fc = FORCED_CALL_SPECS[pid]
        helper_name = prob["helper_name"]
        all_cases = prob["public_cases"] + prob["hidden_cases"]

        # Ordinary named helper
        ord_src = (
            fc["pre_call_code"]
            + helper_name
            + fc["forced_call_args"]
            + fc["reference_post_call"].replace("{OP}", helper_name)
        )
        v_ord = verify_candidate(
            ord_src,
            entry_point=prob["entry_point"],
            cases=all_cases,
            helper_name=helper_name,
            binding=None,
            arm_uses_alias=False,
        )
        if not v_ord["passed"]:
            raise AssertionError(f"Forced-call ordinary reference failed on {pid}: {v_ord}")

        # Bound <H0> alias
        binding = SingleBindRegistry().bind_once(helper_name, helper_token_id, HELPER_TOKEN_SYMBOL)
        alias_src = (
            fc["pre_call_code"]
            + HELPER_TOKEN_SYMBOL
            + fc["forced_call_args"]
            + fc["reference_post_call"].replace("{OP}", HELPER_TOKEN_SYMBOL)
        )
        v_alias = verify_candidate(
            alias_src,
            entry_point=prob["entry_point"],
            cases=all_cases,
            helper_name=helper_name,
            binding=binding,
            arm_uses_alias=True,
        )
        if not v_alias["passed"]:
            raise AssertionError(f"Forced-call alias reference failed on {pid}: {v_alias}")
        if v_alias["runtime_helper_calls"] < 1:
            raise AssertionError(f"Forced-call alias reference executed 0 helper calls on {pid}")
        if len(fc["wrong_next_decisions"]) < 2:
            raise AssertionError(f"Forced-call spec on {pid} needs >=2 distractors")
        rows.append(
            {
                "problem_id": pid,
                "family": prob["family"],
                "utility_regime": prob["utility_regime"],
                "ordinary_passed": v_ord["passed"],
                "alias_passed": v_alias["passed"],
                "alias_runtime_helper_calls": v_alias["runtime_helper_calls"],
            }
        )
    return {"total_verified": len(rows), "all_passed": True, "problems": rows}


def render_forced_call_switch_prompt(
    helper_name: str,
    *,
    exposure_mode: str,
    arm_uses_alias: bool,
    placeholder_op: str = "[OP]",
    exposure_text: str | None = None,
) -> str:
    """Render switch exposure block immediately preceding the forced first call.

    For alias arms, uses `placeholder_op` (`[OP]`) so token ID `h0` NEVER appears
    before the forced call boundary, guaranteeing `pre_call_max_abs_diff == 0.0`.
    """
    spec = HELPER_SPECS[helper_name]
    if arm_uses_alias:
        if exposure_text is None:
            exposure_text = spec.render_exposure(placeholder_op, exposure_mode)
        return (
            "[SYSTEM_SWITCH]\n"
            "A tested runtime helper operator is bound to the single-token alias emitted at the "
            "forced call site below (shown as [OP] below; invoke it by repeating that exact alias "
            "token, never literally \"[OP]\", and do NOT redefine it).\n"
            f"{exposure_text}\n"
            "Continue and complete the Python function directly from the forced call below.\n"
            "[ASSISTANT]\n```python\n"
        )
    if exposure_text is None:
        exposure_text = spec.render_exposure(helper_name, exposure_mode)
    return (
        "[SYSTEM_SWITCH]\n"
        "The following tested runtime helper operator is already bound in the environment "
        "(do NOT redefine it).\n"
        f"{exposure_text}\n"
        "Continue and complete the Python function directly from the forced call below.\n"
        "[ASSISTANT]\n```python\n"
    )


@torch.no_grad()
def _score_candidate_continuation(
    adapter: PairedSwitchAdapter,
    *,
    post_call_cache: Any,
    post_call_pos: int,
    first_next_logits: torch.Tensor,
    cand_token_ids: list[int],
) -> float:
    """Return length-normalized mean log-probability of `cand_token_ids` after forced call."""
    if not cand_token_ids:
        return -1e9
    logp0 = F.log_softmax(first_next_logits.to(torch.float32), dim=-1)[0, cand_token_ids[0]].item()
    if len(cand_token_ids) == 1:
        return float(logp0)
    logits_rest, _ = adapter.forward_from_cache(
        post_call_cache,
        start_pos=post_call_pos,
        new_token_ids=cand_token_ids[:-1],
    )
    logps_rest = F.log_softmax(logits_rest[0].to(torch.float32), dim=-1)
    total = float(logp0)
    for idx, tid in enumerate(cand_token_ids[1:]):
        total += float(logps_rest[idx, tid].item())
    return total / float(len(cand_token_ids))


@torch.no_grad()
def _greedy_complete_from_post_call(
    adapter: PairedSwitchAdapter,
    *,
    post_call_cache: Any,
    post_call_pos: int,
    first_next_logits: torch.Tensor,
    max_new_tokens: int,
    eos_ids: set[int],
    decode_fn: Any,
    checkpoint: Callable[[], None] | None = None,
    generated: list[int] | None = None,
) -> list[int]:
    """Deterministically generate greedy continuation from right after the forced first call."""
    cache = clone_kv_cache(post_call_cache)
    next_logits = first_next_logits
    pos = post_call_pos
    if generated is None:
        generated = []
    for _ in range(max_new_tokens):
        if checkpoint is not None:
            checkpoint()
        tok_id = int(next_logits.argmax(dim=-1).item())
        generated.append(tok_id)
        if tok_id in eos_ids:
            break
        if len(generated) >= 4:
            tail = decode_fn(generated[-4:])
            if "```" in tail:
                break
        inp = torch.tensor([[tok_id]], dtype=torch.long, device=adapter.device)
        pos_ids = torch.tensor([[pos]], dtype=torch.long, device=adapter.device)
        out = adapter.model(
            input_ids=inp,
            position_ids=pos_ids,
            past_key_values=cache,
            use_cache=True,
        )
        cache = out.past_key_values
        next_logits = out.logits[:, -1, :]
        pos += 1
    return generated


def _clean_generated_continuation(raw_text: str) -> str:
    if "```" in raw_text:
        raw_text = raw_text.split("```", 1)[0]
    # Trim trailing blank lines cleanly while preserving leading indentation of first line.
    return raw_text.rstrip() + "\n"


@torch.no_grad()
def evaluate_forced_first_call_cell(
    adapter: PairedSwitchAdapter,
    *,
    problem: dict[str, Any],
    snapshot: dict[str, Any],
    prefill: Any,
    tokenizer_encode: Any,
    tokenizer_decode: Any,
    exposure_mode: str,
    shared_delta_out: torch.Tensor,
    adapted_delta_in: torch.Tensor,
    eos_ids: set[int],
    max_new_tokens: int = 320,
    verifier_timeout: float = 2.0,
    include_ordinary_control: bool = True,
) -> dict[str, Any]:
    """Run one controlled forced-first-call cell on `(problem, exposure_mode)`.

    Compares:
      - `score_only` (`shared_delta_out`, `delta_in = None`)
      - `score_and_input` (`shared_delta_out`, `delta_in = adapted_delta_in`)
      - optionally `ordinary_named_fn` (`delta_out = None`, `delta_in = None`,
        forcing the exact same call `helper_name(...)`)

    Enforces `pre_call_max_abs_diff == 0.0` bit-exact between `score_only` and
    `score_and_input` before `<H0>` enters the context.
    """
    pid = problem["problem_id"]
    helper_name = problem["helper_name"]
    fc = FORCED_CALL_SPECS[pid]
    h0 = adapter.helper_token_id
    prefix_len = len(snapshot["prefix_token_ids"])
    all_cases = problem["public_cases"] + problem["hidden_cases"]

    alias_prompt_text = render_forced_call_switch_prompt(
        helper_name, exposure_mode=exposure_mode, arm_uses_alias=True
    )
    exposure_token_count_alias = len(tokenizer_encode(HELPER_SPECS[helper_name].render_exposure("[OP]", exposure_mode)))
    pre_call_alias_ids = [int(t) for t in tokenizer_encode(alias_prompt_text + fc["pre_call_code"])]
    if h0 in snapshot["prefix_token_ids"] or h0 in pre_call_alias_ids:
        raise AssertionError(f"Helper token ID {h0} appeared before forced call boundary on {pid}")
    forced_args_ids = [int(t) for t in tokenizer_encode(fc["forced_call_args"])]
    forced_alias_seq = [h0] + forced_args_ids

    choice_texts = [fc["correct_next_decision"]] + list(fc["wrong_next_decisions"])
    choice_token_lists = [[int(t) for t in tokenizer_encode(txt)] for txt in choice_texts]

    def _eval_alias_branch(delta_in_vec: torch.Tensor | None) -> dict[str, Any]:
        adapter.set_deltas(shared_delta_out, delta_in_vec)
        pre_logits_seq, cache_pre = adapter.forward_from_cache(
            prefill.past_key_values,
            start_pos=prefix_len,
            new_token_ids=pre_call_alias_ids,
        )
        pre_call_logits = pre_logits_seq[:, -1, :]
        pos_after_pre = prefix_len + len(pre_call_alias_ids)

        post_logits_seq, cache_post = adapter.forward_from_cache(
            cache_pre,
            start_pos=pos_after_pre,
            new_token_ids=forced_alias_seq,
        )
        post_h0_logits = post_logits_seq[:, 0, :]
        post_call_logits = post_logits_seq[:, -1, :]
        pos_after_call = pos_after_pre + len(forced_alias_seq)

        # 1. Next-decision multiple-choice scoring immediately after forced call.
        choice_scores = [
            _score_candidate_continuation(
                adapter,
                post_call_cache=cache_post,
                post_call_pos=pos_after_call,
                first_next_logits=post_call_logits,
                cand_token_ids=toks,
            )
            for toks in choice_token_lists
        ]
        correct_score = choice_scores[0]
        best_wrong = max(choice_scores[1:])
        best_idx = int(max(range(len(choice_scores)), key=lambda i: choice_scores[i]))

        # 2. Deterministic greedy continuation + full isolated verifier check.
        gen_ids = _greedy_complete_from_post_call(
            adapter,
            post_call_cache=cache_post,
            post_call_pos=pos_after_call,
            first_next_logits=post_call_logits,
            max_new_tokens=max_new_tokens,
            eos_ids=eos_ids,
            decode_fn=tokenizer_decode,
        )
        gen_text = _clean_generated_continuation(tokenizer_decode(gen_ids))
        full_src = fc["pre_call_code"] + HELPER_TOKEN_SYMBOL + fc["forced_call_args"] + gen_text
        binding = SingleBindRegistry().bind_once(helper_name, h0, HELPER_TOKEN_SYMBOL)
        verdict = verify_candidate(
            full_src,
            entry_point=problem["entry_point"],
            cases=all_cases,
            helper_name=helper_name,
            binding=binding,
            arm_uses_alias=True,
            timeout_seconds=verifier_timeout,
        )
        return {
            "pre_call_logits": pre_call_logits,
            "post_h0_logits": post_h0_logits,
            "post_call_logits": post_call_logits,
            "decision_choice_correct": best_idx == 0,
            "decision_best_choice_idx": best_idx,
            "decision_logprob_margin": round(float(correct_score - best_wrong), 6),
            "decision_choice_scores": [round(float(s), 6) for s in choice_scores],
            "continuation_passed": bool(verdict["passed"]),
            "passed_cases": int(verdict["passed_cases"]),
            "total_cases": int(verdict["total_cases"]),
            "verifier_status": verdict["status"],
            "runtime_helper_calls": int(verdict.get("runtime_helper_calls", 0)),
            "syntactic_helper_calls": int(verdict.get("syntactic_helper_calls", 0)),
            "first_failure": verdict.get("first_failure"),
            "generated_tokens": len(gen_ids),
            "generated_continuation_preview": gen_text[:300],
        }

    br_so = _eval_alias_branch(None)
    br_si = _eval_alias_branch(adapted_delta_in)

    pre_diff = float((br_so["pre_call_logits"] - br_si["pre_call_logits"]).abs().max().item())
    if pre_diff != 0.0:
        raise RuntimeError(
            f"Pre-call isolation VIOLATED on {pid} ({exposure_mode}): pre_call_max_abs_diff={pre_diff}"
        )
    post_h0_diff = float((br_so["post_h0_logits"] - br_si["post_h0_logits"]).abs().max().item())
    post_call_diff = float((br_so["post_call_logits"] - br_si["post_call_logits"]).abs().max().item())
    post_call_kl = _kl_div_from_logits(br_so["post_call_logits"], br_si["post_call_logits"])

    def _strip_tensors(d: dict[str, Any]) -> dict[str, Any]:
        return {k: v for k, v in d.items() if not isinstance(v, torch.Tensor)}

    out: dict[str, Any] = {
        "problem_id": pid,
        "family": problem["family"],
        "helper_name": helper_name,
        "utility_regime": problem["utility_regime"],
        "exposure_mode": exposure_mode,
        "exposure_tokens_alias": exposure_token_count_alias,
        "pre_call_max_abs_diff": pre_diff,
        "pre_call_isolation_exact": pre_diff == 0.0,
        "post_h0_max_abs_diff": round(post_h0_diff, 6),
        "post_call_max_abs_diff": round(post_call_diff, 6),
        "post_call_kl_div": round(post_call_kl, 6),
        "score_only": _strip_tensors(br_so),
        "score_and_input": _strip_tensors(br_si),
        "delta_continuation_passed": int(br_si["continuation_passed"]) - int(br_so["continuation_passed"]),
        "delta_decision_choice_correct": int(br_si["decision_choice_correct"]) - int(br_so["decision_choice_correct"]),
        "delta_decision_margin": round(
            float(br_si["decision_logprob_margin"] - br_so["decision_logprob_margin"]), 6
        ),
    }

    if include_ordinary_control:
        adapter.set_deltas(None, None)
        ord_prompt_text = render_forced_call_switch_prompt(
            helper_name, exposure_mode=exposure_mode, arm_uses_alias=False
        )
        exposure_token_count_ord = len(
            tokenizer_encode(HELPER_SPECS[helper_name].render_exposure(helper_name, exposure_mode))
        )
        ord_pre_and_call_ids = [
            int(t)
            for t in tokenizer_encode(
                ord_prompt_text + fc["pre_call_code"] + helper_name + fc["forced_call_args"]
            )
        ]
        ord_logits_seq, ord_cache_post = adapter.forward_from_cache(
            prefill.past_key_values,
            start_pos=prefix_len,
            new_token_ids=ord_pre_and_call_ids,
        )
        ord_post_logits = ord_logits_seq[:, -1, :]
        ord_pos = prefix_len + len(ord_pre_and_call_ids)
        ord_scores = [
            _score_candidate_continuation(
                adapter,
                post_call_cache=ord_cache_post,
                post_call_pos=ord_pos,
                first_next_logits=ord_post_logits,
                cand_token_ids=toks,
            )
            for toks in choice_token_lists
        ]
        ord_best_idx = int(max(range(len(ord_scores)), key=lambda i: ord_scores[i]))
        ord_gen_ids = _greedy_complete_from_post_call(
            adapter,
            post_call_cache=ord_cache_post,
            post_call_pos=ord_pos,
            first_next_logits=ord_post_logits,
            max_new_tokens=max_new_tokens,
            eos_ids=eos_ids,
            decode_fn=tokenizer_decode,
        )
        ord_gen_text = _clean_generated_continuation(tokenizer_decode(ord_gen_ids))
        ord_full_src = fc["pre_call_code"] + helper_name + fc["forced_call_args"] + ord_gen_text
        ord_verdict = verify_candidate(
            ord_full_src,
            entry_point=problem["entry_point"],
            cases=all_cases,
            helper_name=helper_name,
            binding=None,
            arm_uses_alias=False,
            timeout_seconds=verifier_timeout,
        )
        out["exposure_tokens_ordinary"] = exposure_token_count_ord
        out["ordinary_named_fn"] = {
            "decision_choice_correct": ord_best_idx == 0,
            "decision_best_choice_idx": ord_best_idx,
            "decision_logprob_margin": round(float(ord_scores[0] - max(ord_scores[1:])), 6),
            "decision_choice_scores": [round(float(s), 6) for s in ord_scores],
            "continuation_passed": bool(ord_verdict["passed"]),
            "passed_cases": int(ord_verdict["passed_cases"]),
            "total_cases": int(ord_verdict["total_cases"]),
            "verifier_status": ord_verdict["status"],
            "runtime_helper_calls": int(ord_verdict.get("runtime_helper_calls", 0)),
            "syntactic_helper_calls": int(ord_verdict.get("syntactic_helper_calls", 0)),
            "first_failure": ord_verdict.get("first_failure"),
            "generated_tokens": len(ord_gen_ids),
            "generated_continuation_preview": ord_gen_text[:300],
        }
    return out


@dataclass(frozen=True)
class ContextScarcePrediction:
    problem_id: str
    family: str
    exposure_mode: str
    symptom_match_score: float
    manual_absent: bool
    transcript_depends_on_helper: bool
    decision: str  # "ENABLE_INPUT_EMBEDDING" or "NO_INPUT_BENEFIT"


def predict_context_scarce_input_benefit(
    snapshot: dict[str, Any],
    *,
    exposure_mode: str,
    min_symptom_match_score: float = 0.50,
) -> ContextScarcePrediction:
    """Frozen helper-agnostic Rung 2 rule predicting when `E_in[<H0>]` helps after the call.

    Uses strictly pre-switch transcript features and generation-time exposure mode
    (zero oracle `utility_regime`, zero hidden tests, zero family lookup tables).

    Prediction rule (frozen BEFORE fresh validation families):
      ENABLE_INPUT_EMBEDDING iff (exposure_mode == "compact_signature")
                             AND (transcript symptom_match_score >= min_symptom_match_score)
      NO_INPUT_BENEFIT       otherwise (full manual present, cheap summary retained, or decoy).
    """
    sanitized = dict(snapshot)
    sanitized["utility_regime"] = "REDACTED"
    base_pred = predict_switch_benefit(sanitized)
    depends = float(base_pred.symptom_match_score) >= float(min_symptom_match_score)
    manual_absent = exposure_mode == "compact_signature"
    decision = "ENABLE_INPUT_EMBEDDING" if (manual_absent and depends) else "NO_INPUT_BENEFIT"
    return ContextScarcePrediction(
        problem_id=snapshot["problem_id"],
        family=snapshot["family"],
        exposure_mode=exposure_mode,
        symptom_match_score=float(base_pred.symptom_match_score),
        manual_absent=manual_absent,
        transcript_depends_on_helper=depends,
        decision=decision,
    )


def evaluate_rung2_context_scarce(
    cells: list[dict[str, Any]],
    *,
    predictions_by_key: dict[tuple[str, str], ContextScarcePrediction] | None = None,
    min_replicated_families: int = 2,
) -> dict[str, Any]:
    """Evaluate the 2x2 context-scarce Rung 2 interaction, frozen predictor, and cheap-summary audit.

    Checks BOTH:
      1. `continuation_passed` (end-to-end verified execution after forced first call)
      2. `decision_choice_correct` (controlled immediate next-decision choice after forced call)

    Enforces:
      - Bit-exact `pre_call_max_abs_diff == 0.0` on every cell.
      - Positive 2x2 interaction: gain in `(compact_signature, non-decoy)` strictly
        exceeds gain in `(full_manual, non-decoy)` AND `(compact_signature, decoy)`.
      - Replication across >= `min_replicated_families` distinct families.
      - Frozen helper-agnostic predictor beats `always_enable`, `never_enable`, and
        `exposure_only` (manual-absent ignoring decoy) on realized post-call gain.
      - Explicit cheap-summary sanity audit comparing `score_and_input(compact_signature)`
        against `ordinary_named_fn(cheap_summary)` and `score_only(cheap_summary)`.
    """
    if not cells:
        raise ValueError("evaluate_rung2_context_scarce requires non-empty cells")

    all_pre_exact = all(bool(c.get("pre_call_isolation_exact", False)) for c in cells)
    max_pre_diff = max(float(c.get("pre_call_max_abs_diff", 0.0)) for c in cells)

    def _agg(sub: list[dict[str, Any]]) -> dict[str, Any]:
        n = len(sub)
        if n == 0:
            return {"n": 0}
        so_pass = sum(1 for c in sub if c["score_only"]["continuation_passed"])
        si_pass = sum(1 for c in sub if c["score_and_input"]["continuation_passed"])
        joint_only = sum(
            1 for c in sub if c["score_and_input"]["continuation_passed"] and not c["score_only"]["continuation_passed"]
        )
        score_only_wins = sum(
            1 for c in sub if c["score_only"]["continuation_passed"] and not c["score_and_input"]["continuation_passed"]
        )
        both_solved = sum(
            1 for c in sub if c["score_only"]["continuation_passed"] and c["score_and_input"]["continuation_passed"]
        )
        neither_solved = n - joint_only - score_only_wins - both_solved
        so_dec = sum(1 for c in sub if c["score_only"]["decision_choice_correct"])
        si_dec = sum(1 for c in sub if c["score_and_input"]["decision_choice_correct"])
        mean_margin_so = sum(float(c["score_only"]["decision_logprob_margin"]) for c in sub) / n
        mean_margin_si = sum(float(c["score_and_input"]["decision_logprob_margin"]) for c in sub) / n
        mean_kl = sum(float(c.get("post_call_kl_div", 0.0)) for c in sub) / n
        out_agg: dict[str, Any] = {
            "n": n,
            "score_only_pass": so_pass,
            "score_and_input_pass": si_pass,
            "joint_only_solves": joint_only,
            "score_only_solves": score_only_wins,
            "both_solved": both_solved,
            "neither_solved": neither_solved,
            "net_new_joint_solves": joint_only - score_only_wins,
            "score_only_pass_rate": round(so_pass / n, 4),
            "score_and_input_pass_rate": round(si_pass / n, 4),
            "delta_pass_rate": round((si_pass - so_pass) / n, 4),
            "score_only_decision_correct": so_dec,
            "score_and_input_decision_correct": si_dec,
            "score_only_decision_acc": round(so_dec / n, 4),
            "score_and_input_decision_acc": round(si_dec / n, 4),
            "delta_decision_acc": round((si_dec - so_dec) / n, 4),
            "score_only_mean_margin": round(mean_margin_so, 4),
            "score_and_input_mean_margin": round(mean_margin_si, 4),
            "delta_mean_margin": round(mean_margin_si - mean_margin_so, 4),
            "mean_fixed_output_row_post_call_kl": round(mean_kl, 4),
            "mean_exposure_tokens_alias": round(
                sum(float(c.get("exposure_tokens_alias", 0)) for c in sub) / n, 1
            ),
        }
        if all("ordinary_named_fn" in c for c in sub):
            ord_pass = sum(1 for c in sub if c["ordinary_named_fn"]["continuation_passed"])
            ord_dec = sum(1 for c in sub if c["ordinary_named_fn"]["decision_choice_correct"])
            ord_margin = sum(float(c["ordinary_named_fn"]["decision_logprob_margin"]) for c in sub) / n
            out_agg.update(
                {
                    "ordinary_pass": ord_pass,
                    "ordinary_pass_rate": round(ord_pass / n, 4),
                    "ordinary_decision_correct": ord_dec,
                    "ordinary_decision_acc": round(ord_dec / n, 4),
                    "ordinary_mean_margin": round(ord_margin, 4),
                    "mean_exposure_tokens_ordinary": round(
                        sum(float(c.get("exposure_tokens_ordinary", 0)) for c in sub) / n, 1
                    ),
                }
            )
        return out_agg

    # 2x2 matrix cells (plus cheap_summary tier if present).
    matrix: dict[str, dict[str, Any]] = {}
    for exp in ("full_manual", "compact_signature", "cheap_summary"):
        exp_cells = [c for c in cells if c["exposure_mode"] == exp]
        if not exp_cells:
            continue
        useful = [c for c in exp_cells if c["utility_regime"] != "irrelevant_decoy"]
        decoy = [c for c in exp_cells if c["utility_regime"] == "irrelevant_decoy"]
        matrix[exp] = {
            "all": _agg(exp_cells),
            "helper_dependent": _agg(useful),
            "irrelevant_decoy": _agg(decoy),
        }

    # Family replication check in `(compact_signature, helper_dependent)` vs `(full_manual, helper_dependent)`.
    families = sorted({c["family"] for c in cells})
    by_family: dict[str, dict[str, Any]] = {}
    replicated_pass_families: list[str] = []
    replicated_decision_families: list[str] = []
    replicated_either_families: list[str] = []
    for fam in families:
        fam_compact_use = [
            c
            for c in cells
            if c["family"] == fam
            and c["exposure_mode"] == "compact_signature"
            and c["utility_regime"] != "irrelevant_decoy"
        ]
        fam_full_use = [
            c
            for c in cells
            if c["family"] == fam
            and c["exposure_mode"] == "full_manual"
            and c["utility_regime"] != "irrelevant_decoy"
        ]
        fam_compact_decoy = [
            c
            for c in cells
            if c["family"] == fam
            and c["exposure_mode"] == "compact_signature"
            and c["utility_regime"] == "irrelevant_decoy"
        ]
        fam_cheap_use = [
            c
            for c in cells
            if c["family"] == fam
            and c["exposure_mode"] == "cheap_summary"
            and c["utility_regime"] != "irrelevant_decoy"
        ]
        c_agg = _agg(fam_compact_use)
        f_agg = _agg(fam_full_use)
        d_agg = _agg(fam_compact_decoy)
        ch_agg = _agg(fam_cheap_use) if fam_cheap_use else None

        pass_gain = float(c_agg.get("delta_pass_rate", 0.0))
        dec_gain = float(c_agg.get("delta_decision_acc", 0.0))
        if pass_gain > 0.0:
            replicated_pass_families.append(fam)
        if dec_gain > 0.0:
            replicated_decision_families.append(fam)
        if pass_gain > 0.0 or dec_gain > 0.0:
            replicated_either_families.append(fam)
        by_family[fam] = {
            "compact_signature_helper_dependent": c_agg,
            "full_manual_helper_dependent": f_agg,
            "compact_signature_decoy": d_agg,
            "cheap_summary_helper_dependent": ch_agg,
        }

    # Core 2x2 interaction quantities (on BOTH continuation pass rate and next-decision accuracy).
    cm_use = matrix.get("compact_signature", {}).get("helper_dependent", {})
    fm_use = matrix.get("full_manual", {}).get("helper_dependent", {})
    cm_dec = matrix.get("compact_signature", {}).get("irrelevant_decoy", {})
    ch_use = matrix.get("cheap_summary", {}).get("helper_dependent", {})

    pass_gain_target = float(cm_use.get("delta_pass_rate", 0.0))
    pass_gain_full = float(fm_use.get("delta_pass_rate", 0.0))
    pass_gain_decoy = float(cm_dec.get("delta_pass_rate", 0.0))
    dec_gain_target = float(cm_use.get("delta_decision_acc", 0.0))
    dec_gain_full = float(fm_use.get("delta_decision_acc", 0.0))
    dec_gain_decoy = float(cm_dec.get("delta_decision_acc", 0.0))

    pass_interaction_manual = round(pass_gain_target - pass_gain_full, 4)
    pass_interaction_decoy = round(pass_gain_target - pass_gain_decoy, 4)
    dec_interaction_manual = round(dec_gain_target - dec_gain_full, 4)
    dec_interaction_decoy = round(dec_gain_target - dec_gain_decoy, 4)

    interaction_on_pass = (
        pass_gain_target > 0.0
        and pass_interaction_manual > 0.0
        and pass_interaction_decoy > 0.0
        and len(replicated_pass_families) >= min_replicated_families
    )
    interaction_on_decision = (
        dec_gain_target > 0.0
        and dec_interaction_manual > 0.0
        and dec_interaction_decoy > 0.0
        and len(replicated_decision_families) >= min_replicated_families
    )
    interaction_replicated = bool(all_pre_exact and (interaction_on_pass or interaction_on_decision))

    # Frozen prediction-rule scoring over the 2x2 cells (`full_manual` + `compact_signature`).
    # Realized cell net benefit combines verified continuation gain + decision choice gain
    # minus a small setup overhead penalty (0.05) so neutral 0-gain cells count as negative
    # net utility (testing that the rule avoids unnecessary input-row updates!).
    two_by_two_cells = [c for c in cells if c["exposure_mode"] in ("full_manual", "compact_signature")]
    policy_eval: dict[str, Any] = {}
    predictor_beats_all_baselines = False
    if predictions_by_key is not None and two_by_two_cells:
        policies = ("frozen_interaction_rule", "always_enable", "never_enable", "exposure_only_ignore_decoy")
        decs: dict[str, list[str]] = {p: [] for p in policies}
        utilities: list[float] = []
        cell_rows = []
        for c in two_by_two_cells:
            key = (c["problem_id"], c["exposure_mode"])
            pred = predictions_by_key[key]
            # Primary utility: verified continuation delta + 0.5 * decision-choice delta - 0.05 overhead.
            raw_gain = float(c["delta_continuation_passed"]) + 0.5 * float(c["delta_decision_choice_correct"])
            net_u = raw_gain - 0.05
            utilities.append(net_u)
            decs["frozen_interaction_rule"].append(pred.decision)
            decs["always_enable"].append("ENABLE_INPUT_EMBEDDING")
            decs["never_enable"].append("NO_INPUT_BENEFIT")
            decs["exposure_only_ignore_decoy"].append(
                "ENABLE_INPUT_EMBEDDING" if c["exposure_mode"] == "compact_signature" else "NO_INPUT_BENEFIT"
            )
            cell_rows.append(
                {
                    "problem_id": c["problem_id"],
                    "family": c["family"],
                    "exposure_mode": c["exposure_mode"],
                    "utility_regime": c["utility_regime"],
                    "frozen_decision": pred.decision,
                    "symptom_match_score": pred.symptom_match_score,
                    "delta_continuation_passed": c["delta_continuation_passed"],
                    "delta_decision_choice_correct": c["delta_decision_choice_correct"],
                    "realized_net_utility": round(net_u, 4),
                }
            )
        wins_total = sum(1 for u in utilities if u > 0.0)
        losses_total = sum(1 for u in utilities if u <= 0.0)
        pol_stats = {}
        for pol in policies:
            ds = decs[pol]
            tot_u = sum(u if d == "ENABLE_INPUT_EMBEDDING" else 0.0 for d, u in zip(ds, utilities))
            tp = sum(1 for d, u in zip(ds, utilities) if d == "ENABLE_INPUT_EMBEDDING" and u > 0.0)
            tn = sum(1 for d, u in zip(ds, utilities) if d == "NO_INPUT_BENEFIT" and u <= 0.0)
            fp = sum(1 for d, u in zip(ds, utilities) if d == "ENABLE_INPUT_EMBEDDING" and u <= 0.0)
            fn = sum(1 for d, u in zip(ds, utilities) if d == "NO_INPUT_BENEFIT" and u > 0.0)
            wr = tp / wins_total if wins_total else 0.0
            lr = tn / losses_total if losses_total else 0.0
            pol_stats[pol] = {
                "total_net_utility": round(tot_u, 4),
                "enable_count": tp + fp,
                "skip_count": tn + fn,
                "wins_predicted": tp,
                "losses_predicted": tn,
                "win_recall": round(wr, 4),
                "loss_recall": round(lr, 4),
                "balanced_accuracy": round(0.5 * (wr + lr), 4),
            }
        frz = pol_stats["frozen_interaction_rule"]
        beats_always = frz["total_net_utility"] > pol_stats["always_enable"]["total_net_utility"]
        beats_never = frz["total_net_utility"] > pol_stats["never_enable"]["total_net_utility"]
        beats_exp_only = frz["total_net_utility"] > pol_stats["exposure_only_ignore_decoy"]["total_net_utility"]
        recalls_ok = frz["win_recall"] >= 0.6 and frz["loss_recall"] >= 0.6
        predictor_beats_all_baselines = bool(
            wins_total > 0 and losses_total > 0 and beats_always and beats_never and beats_exp_only and recalls_ok
        )
        policy_eval = {
            "total_2x2_cells": len(two_by_two_cells),
            "realized_positive_cells": wins_total,
            "realized_nonpositive_cells": losses_total,
            "beats_always_enable": beats_always,
            "beats_never_enable": beats_never,
            "beats_exposure_only_ignore_decoy": beats_exp_only,
            "win_and_loss_recall_ge_60pct": recalls_ok,
            "predictor_beats_all_baselines": predictor_beats_all_baselines,
            "policies": pol_stats,
            "rows": cell_rows,
        }

    # Cheap-summary sanity audit: compare score_and_input(compact_signature) vs ordinary(cheap_summary).
    cheap_summary_audit: dict[str, Any] = {"evaluated": bool(ch_use)}
    cheap_summary_not_strictly_better = True
    if ch_use:
        si_compact_pass = float(cm_use.get("score_and_input_pass_rate", 0.0))
        si_compact_dec = float(cm_use.get("score_and_input_decision_acc", 0.0))
        ord_cheap_pass = float(ch_use.get("ordinary_pass_rate", 0.0)) if "ordinary_pass_rate" in ch_use else None
        ord_cheap_dec = float(ch_use.get("ordinary_decision_acc", 0.0)) if "ordinary_decision_acc" in ch_use else None
        so_cheap_pass = float(ch_use.get("score_only_pass_rate", 0.0))
        so_cheap_dec = float(ch_use.get("score_only_decision_acc", 0.0))
        cheap_toks_ord = ch_use.get("mean_exposure_tokens_ordinary")
        compact_toks_alias = cm_use.get("mean_exposure_tokens_alias")
        # Honest check: does score_and_input(compact_signature) at least match ordinary(cheap_summary)
        # (while using fewer exposure tokens), or does ordinary(cheap_summary) beat it?
        if ord_cheap_pass is not None and ord_cheap_dec is not None:
            cheap_summary_not_strictly_better = (
                si_compact_pass >= ord_cheap_pass and si_compact_dec >= ord_cheap_dec
            )
            starvation_flag = ord_cheap_pass > si_compact_pass
        else:
            cheap_summary_not_strictly_better = si_compact_pass >= so_cheap_pass
            starvation_flag = so_cheap_pass > si_compact_pass
        cheap_summary_audit.update(
            {
                "score_and_input_compact_pass_rate": si_compact_pass,
                "score_and_input_compact_decision_acc": si_compact_dec,
                "ordinary_cheap_summary_pass_rate": ord_cheap_pass,
                "ordinary_cheap_summary_decision_acc": ord_cheap_dec,
                "score_only_cheap_summary_pass_rate": so_cheap_pass,
                "score_only_cheap_summary_decision_acc": so_cheap_dec,
                "mean_compact_exposure_tokens": compact_toks_alias,
                "mean_cheap_summary_tokens": cheap_toks_ord,
                "mean_full_manual_tokens": fm_use.get("mean_exposure_tokens_ordinary")
                or fm_use.get("mean_exposure_tokens_alias"),
                "only_works_by_starving_cheap_summary": bool(starvation_flag),
                "matches_or_beats_ordinary_cheap_summary": bool(cheap_summary_not_strictly_better),
            }
        )

    rung2_structural_passed = bool(
        all_pre_exact
        and interaction_replicated
        and (predictor_beats_all_baselines if predictions_by_key is not None else True)
    )
    if rung2_structural_passed and cheap_summary_not_strictly_better:
        verdict = "RUNG2_EARNED_WITH_CHEAP_SUMMARY_PARITY_OR_WIN"
        eligible_for_rung3 = True
    elif rung2_structural_passed:
        verdict = "RUNG2_STRUCTURAL_INTERACTION_ONLY_ORDINARY_CHEAP_SUMMARY_HIGHER"
        eligible_for_rung3 = False
    else:
        verdict = "RUNG2_CONTEXT_SCARCE_NOT_EARNED"
        eligible_for_rung3 = False

    # First-gate verified-solves accounting (joint-only vs score-only by family in compact_signature).
    compact_joint_only_total = int(cm_use.get("joint_only_solves", 0))
    compact_score_only_total = int(cm_use.get("score_only_solves", 0))
    families_with_net_new_joint_solves = sorted(
        fam
        for fam, fdata in by_family.items()
        if int(fdata["compact_signature_helper_dependent"].get("net_new_joint_solves", 0)) > 0
    )
    first_gate_part1a_passed = bool(
        all_pre_exact
        and compact_joint_only_total > compact_score_only_total
        and len(families_with_net_new_joint_solves) >= min_replicated_families
    )
    first_gate_verified_solves_summary = {
        "compact_helper_dependent_joint_only_solves": compact_joint_only_total,
        "compact_helper_dependent_score_only_solves": compact_score_only_total,
        "compact_helper_dependent_net_new_joint_solves": compact_joint_only_total - compact_score_only_total,
        "full_manual_helper_dependent_joint_only_solves": int(fm_use.get("joint_only_solves", 0)),
        "full_manual_helper_dependent_score_only_solves": int(fm_use.get("score_only_solves", 0)),
        "compact_decoy_joint_only_solves": int(cm_dec.get("joint_only_solves", 0)),
        "compact_decoy_score_only_solves": int(cm_dec.get("score_only_solves", 0)),
        "families_with_net_new_joint_solves": families_with_net_new_joint_solves,
        "first_gate_part1a_passed": first_gate_part1a_passed,
    }

    return {
        "stage": "stage2_context_scarce_rung2",
        "verdict": verdict,
        "rung2_structural_interaction_passed": rung2_structural_passed,
        "eligible_for_rung3": eligible_for_rung3,
        "first_gate_verified_solves": first_gate_verified_solves_summary,
        "all_pre_call_isolation_exact": all_pre_exact,
        "max_pre_call_abs_diff": max_pre_diff,
        "families_evaluated": families,
        "min_replicated_families": min_replicated_families,
        "replicated_pass_families": replicated_pass_families,
        "replicated_decision_families": replicated_decision_families,
        "replicated_either_families": replicated_either_families,
        "interaction_summary": {
            "pass_gain_compact_helper_dependent": pass_gain_target,
            "pass_gain_full_manual_helper_dependent": pass_gain_full,
            "pass_gain_compact_decoy": pass_gain_decoy,
            "pass_interaction_vs_full_manual": pass_interaction_manual,
            "pass_interaction_vs_decoy": pass_interaction_decoy,
            "decision_gain_compact_helper_dependent": dec_gain_target,
            "decision_gain_full_manual_helper_dependent": dec_gain_full,
            "decision_gain_compact_decoy": dec_gain_decoy,
            "decision_interaction_vs_full_manual": dec_interaction_manual,
            "decision_interaction_vs_decoy": dec_interaction_decoy,
            "interaction_on_pass": interaction_on_pass,
            "interaction_on_decision": interaction_on_decision,
        },
        "matrix": matrix,
        "by_family": by_family,
        "frozen_predictor_evaluation": policy_eval,
        "cheap_summary_sanity_audit": cheap_summary_audit,
    }
