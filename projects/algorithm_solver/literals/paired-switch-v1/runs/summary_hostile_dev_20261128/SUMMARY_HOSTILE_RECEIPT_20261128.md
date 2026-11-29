# BITS `paired-switch-summary-hostile-v1` Development Receipt (2026-11-28)

**Experiment ID:** `paired-switch-summary-hostile-v1` (separate from frozen `paired-switch-v1`; `PROTOCOL.md` and `rung3_contract.json` untouched)  
**Pinned Protocol & Code Commit:** `5a15573da1494394c74eda5fcd673405ad8a0f2a` (`bits/summary-hostile-dev`)  
**Contract SHA-256:** `53e76f959af16d835e22a2df10353a46c75f17b045be50de20a6f187946869d7` ([summary_hostile_contract.json](../../summary_hostile_contract.json))  
**Protocol Spec:** [SUMMARY_HOSTILE_PROTOCOL.md](../../SUMMARY_HOSTILE_PROTOCOL.md)  
**Model & Hardware:** `/home/x/models/hf/Qwen/Qwen3-4B-Instruct-2507-cdbee75f` (`bfloat16`, ROCm 7.2, `Radeon 8060S Graphics` on `jupiter`, `--reserved-token-id 151670`)  
**Exclusive GPU Lease:** `agent-bus` leases `jupiter` + `jupiter-gpu` (`s_mx12was8d11f480f97a4`, released cleanly immediately after run) + OS `ExclusiveGpuLease` (`flock_plus_continuous_watchdog`, `5,125.93s` held, `7,632` `rocm-smi` polls at `0.5s`, **`0` mid-run intrusions**)  
**Holdout Status:** `SEALED` (untouched)  
**Rung 4 Status:** `LOCKED_PENDING_RUNG3_WIN`  
**Raw Receipt & Log:** [summary_hostile_step1_receipt.json](summary_hostile_step1_receipt.json) · [run.log](run.log)

---

## Executive Verdict

- **Frozen Scorer Verdict:** **`PARK_ON_DEV_STEP1A_NO_CAUSAL_WIN`** (`proceed_to_rung2 = False`, `eligible_for_rung3 = False`).
- **Step 1a (Matched Single Forced-Call Completion, 9 Helper-Dependent Problems across 3 Fresh Families):**
  - **`0/9` verified solves** across all four compact/summary arms (`score_and_input = 0/9`, `copied_out_input_disabled = 0/9`, `score_only_independent = 0/9`, `ordinary_named_fn` with live `60`-token summary = `0/9`; `net_new_joint_solves = 0`).
  - `ordinary_named_fn` with the full ~1,357–1,518 token manual (`full_manual` ceiling) passed **`1/9`** (`acl_03_failover_router_audit`: `ordinary_named_fn = True`, `copied_out_input_disabled = True`, `score_and_input = False` regression).
  - Pre-call isolation was bit-exact (`pre_call_max_abs_diff = 0.0`) on `21/21` Step 1a cells; hard L2 norm cap (`||delta_in||_2 <= 0.50`) held on all 3 helpers (`0.500/0.500`, projected on 8, 9, and 11 steps).
- **Step 1b (Equal Total Wall-Clock Budget — `240.0s` per Family per Arm):**
  - **`0/9` verified solves** across all four arms (`score_only_alias = 0/9`, `score_and_input_alias = 0/9`, `copied_out_input_disabled = 0/9`, `ordinary_named_fn = 0/9`).
  - Under the runner's exact charged elapsed time, `score_and_input_alias` (and `copied_out_input_disabled` billed identically) spent **`239.58s` / `240.0s`** (`ledger_settlement`), **`238.82s` / `240.0s`** (`grid_drone_dispatch`), and **`214.80s` / `240.0s`** (`packet_router_acl`) in setup (`resident_model_setup + prefill + teacher_corpus + 24-step fit`), leaving `0.46s`, `1.26s`, and `25.23s` for solving and exhausting budget on every problem (`9/9` `budget_timeout`, counted strictly as `solved = False` with no retries).
  - By contrast, `ordinary_named_fn` spent `13.30s–14.43s` in total setup (including live `60`-token summary generation) and had `222.09s–225.90s` for generation and verification, yet still scored `0/9` on these tasks.
- **Decision:** Park this single-row input-embedding installation recipe on development. Keep all 12 summary-hostile problems on the spent development ledger, keep the sealed holdout closed, and keep Rung 4 locked.

---

## Live Summary & Norm-Capped Distillation Diagnostics

KL drop is recorded strictly as an optimization diagnostic, not as a verified solve.

| Family | Helper | Live Summary Tokens / Full Manual | Summary Wall Time | Corpus Build | `score_only` Post-KL | `score_and_input` Post-KL (Drop) | `||delta_out||_2` | `||delta_in||_2` / Cap (Capped Steps) | `si` Fit Time |
| :--- | :--- | ---: | ---: | ---: | :--- | :--- | ---: | :--- | ---: |
| `ledger_settlement` | `reconcile_wire_entry` | `60 / 1,494` (`4.0%`) | `8.24 s` | `22.90 s` | `1.343 -> 1.343` | `1.343 -> 1.076` (`-19.9%`) | `1.718` | `0.500 / 0.500` (`8`) | `212.2 s` |
| `packet_router_acl` | `evaluate_acl_hop` | `60 / 1,357` (`4.4%`) | `7.53 s` | `20.38 s` | `1.282 -> 1.282` | `1.282 -> 1.017` (`-20.7%`) | `1.965` | `0.500 / 0.500` (`9`) | `188.2 s` |
| `grid_drone_dispatch` | `step_drone_mission` | `60 / 1,518` (`4.0%`) | `8.02 s` | `22.25 s` | `1.177 -> 1.177` | `1.177 -> 1.148` (`-2.4%`) | `1.720` | `0.500 / 0.500` (`11`) | `210.3 s` |

---

## Step 1a: Matched Single Forced-Call Results (`pre_call_max_abs_diff = 0.0` on 21/21 Cells)

Helper-dependent problems (`n = 3` per family, `9` total):

| Family | `copied_out_input_disabled` Pass (Dec) | `score_only_independent` Pass | `score_and_input` Pass (Dec) | `ordinary_named_fn` (Live 60-tok Summary) Pass (Dec) | `full_manual` Ceiling (`ord` / `copied` / `si`) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| `ledger_settlement` | `0/3` (`1/3`) | `0/3` | `0/3` (`2/3`) | `0/3` (`3/3`) | `0/3` / `0/3` / `0/3` |
| `packet_router_acl` | `0/3` (`0/3`) | `0/3` | `0/3` (`0/3`) | `0/3` (`2/3`) | `1/3` / `1/3` / `0/3` |
| `grid_drone_dispatch` | `0/3` (`0/3`) | `0/3` | `0/3` (`0/3`) | `0/3` (`2/3`) | `0/3` / `0/3` / `0/3` |
| **Total (Helper-Dependent)** | **`0/9`** (`1/9`) | **`0/9`** | **`0/9`** (`2/9`) | **`0/9`** (`7/9`) | **`1/9` / `1/9` / `0/9`** |

Irrelevant decoys (`n = 3`, excluded from helper-dependent solve gate): `led_04` `0/4` arms passed, `acl_04` `0/4` arms passed, `drn_04` passed on `score_and_input` and `ordinary_named_fn` (`copied = False`, `so_ind = False`).

---

## Step 1b: Equal Total Wall-Clock Budget (`240.0 s` per Family per Arm)

Every arm is charged cold `resident_model_setup` (`2.90 s`) + shared prefix prefill + arm-specific preparation (`corpus + fit` for alias arms; `corpus + copied_fit` billed identically to `copied_out_input_disabled`; live summary generation for `ordinary_named_fn`) + generation/retries + verification.

| Family | Arm | Verified Solves | Charged Elapsed | Setup Charged (Shared + Fit/Summary) | Generation + Verify Time | Problem Statuses (Attempts Started) | `pre_exact` |
| :--- | :--- | :---: | ---: | ---: | ---: | :--- | :---: |
| `ledger_settlement` | `score_only_alias` | `0/3` | `240.09 s` | `133.30 s` | `106.79 s` | `fail(3)`, `budget_timeout(3)`, `budget_timeout(0)` | n/a |
| `ledger_settlement` | `score_and_input_alias` | `0/3` | `240.03 s` | `239.58 s` | `0.46 s` | `budget_timeout(1)`, `budget_timeout(0)`, `budget_timeout(0)` | n/a |
| `ledger_settlement` | `copied_out_input_disabled` | `0/3` | `240.04 s` | `239.58 s` | `0.46 s` | `budget_timeout(1)`, `budget_timeout(0)`, `budget_timeout(0)` | `True` |
| `ledger_settlement` | `ordinary_named_fn` | `0/3` | `240.06 s` | `14.43 s` | `225.63 s` | `fail(3)`, `syntax_or_load_error(3)`, `budget_timeout(2)` | n/a |
| `packet_router_acl` | `score_only_alias` | `0/3` | `240.05 s` | `118.70 s` | `121.35 s` | `fail(3)`, `fail(3)`, `budget_timeout(2)` | n/a |
| `packet_router_acl` | `score_and_input_alias` | `0/3` | `240.06 s` | `214.80 s` | `25.26 s` | `budget_timeout(2)`, `budget_timeout(0)`, `budget_timeout(0)` | n/a |
| `packet_router_acl` | `copied_out_input_disabled` | `0/3` | `240.05 s` | `214.80 s` | `25.25 s` | `budget_timeout(3)`, `budget_timeout(0)`, `budget_timeout(0)` | `True` |
| `packet_router_acl` | `ordinary_named_fn` | `0/3` | `239.41 s` | `13.30 s` | `226.11 s` | `fail(3)`, `syntax_or_load_error(3)`, `budget_timeout(2)` | n/a |
| `grid_drone_dispatch` | `score_only_alias` | `0/3` | `240.02 s` | `132.10 s` | `107.92 s` | `syntax_or_load_error(3)`, `budget_timeout(2)`, `budget_timeout(0)` | n/a |
| `grid_drone_dispatch` | `score_and_input_alias` | `0/3` | `240.09 s` | `238.82 s` | `1.26 s` | `budget_timeout(1)`, `budget_timeout(0)`, `budget_timeout(0)` | n/a |
| `grid_drone_dispatch` | `copied_out_input_disabled` | `0/3` | `240.09 s` | `238.82 s` | `1.26 s` | `budget_timeout(1)`, `budget_timeout(0)`, `budget_timeout(0)` | `True` |
| `grid_drone_dispatch` | `ordinary_named_fn` | `0/3` | `240.07 s` | `13.87 s` | `226.20 s` | `timeout(3)`, `budget_timeout(3)`, `budget_timeout(0)` | n/a |

---

## Honest Takeaways

1. **Zero causal verified solve gain:** Even in uncapped Step 1a (where `score_and_input` completed all 9 problems without budget exhaustion), it produced `0/9` verified solves versus `0/9` for `copied_out_input_disabled`, `0/9` for `score_only_independent`, and `0/9` for `ordinary_named_fn(generated_summary)`, while trailing `ordinary_named_fn(generated_summary)` sharply on next-decision accuracy (`2/9` vs `7/9`).
2. **Ceiling effect on `Qwen3-4B-Instruct-2507`:** Even with the full ~1,400–1,500 token manuals in context (`full_manual`), `Qwen3-4B-Instruct-2507` solved only `1/9` problems (`acl_03`), and on that single solvable problem the learned input row regressed `copied_out_input_disabled` (`True -> False`).
3. **Equal-time wall-clock cost:** On ~1,400–1,500 token manuals, 24 steps of joint single-row context distillation consumed `214.8s–239.6s` of the `240.0s` family budget before generation could finish even the first problem, confirming that the adaptation overhead dominates wall-clock time relative to live summary generation (`13.3s–14.4s` total setup).
