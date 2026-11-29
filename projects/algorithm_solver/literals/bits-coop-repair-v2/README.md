# BITS Two-Agent Cooperative Repair v2 (`bits-coop-repair-v2`)

**Status: CPU benchmark, leak-free isolation audit, receiver-only adversaries, and exact schema Bayes ceilings complete and verified (`$0` GPU spend). `jupiter` is NOT reserved; Exp 3 reassignment stays OFF.**

Versioned correction to [`../bits-coop-repair-v1/`](../bits-coop-repair-v1/) (which is preserved untouched with recommended GPU cap `0`).

## What v2 Fixes

1. **Zero receiver-side leak:** `task_id` and `group_id` remain strictly with the scorer; candidate patches contain only `{patch_id, code}` (no English spoiler tags); every 4-way paired `trace_disambiguated` group (`48` groups = `192` tasks) exposes a **byte-for-byte identical pre-message receiver view** across 4 tasks requiring 4 distinct repairs (`{P0, P1, P2, P3}` bijection). All 4 silence/receiver-only adversaries (including the exact v1 token-overlap attack and a Bayes-optimal pre-message oracle) score `<= 25.0%` (`48/192`, `24/96` on untouched `family_holdout`).
2. **Real headroom for one predeclared claim (Claim A — more verified repairs at `<= 24` wire bits and matched compute on untouched families):** Exact Bayes ceilings on untouched `family_holdout` (`96` `trace_disambiguated` tasks across `6` untouched families, $\chi(G_f) = 4$):
   - `silence_0b` (`0` wire bits): **`25.0%`** (`24/96`)
   - `typed_record_10b` (`16` wire bits) & `typed_fact_set_20b` (`<=24` wire bits): **`50.0%`** (`48/96`, `50.0 pp` headroom)
   - `typed_extended_16b` (`16` wire bits, strongest 6-field domain-general fixed code): **`62.5%`** (`60/96`, **`37.5 pp` headroom**)
   - `fixed_5x16_20b` & `fixed_4x32_20b` (`20` payload / `24` wire bits): **`100.0%`** (`96/96` oracle feasibility); payload-changed matched pre-message shuffle collapses to **`0/192` (`0.0%`)** (`12/12` singleton sanity controls reported strictly separately).

## Run CPU Verification

```bash
python3 -I projects/algorithm_solver/literals/bits-coop-repair-v2/test_coop_repair_v2.py
python3 -I projects/algorithm_solver/literals/bits-coop-repair-v2/eval_harness_v2.py --verify-unique
```
