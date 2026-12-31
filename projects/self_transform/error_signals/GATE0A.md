North-star link: [G1](../README.md#g1-self-awareness) is the earliest unresolved goal in canonical `G1 -> G2 -> G3 -> G4 -> G5 -> G6` order, asking whether Inkling's internal signals catch more wrong answers at a fixed review budget than calibrated ordinary confidence, text, and raw margin.
Headroom check: Zero unscreened public saved-state archives in Gamma meet G1's reopen bar; under direct review-budget sensitivity and full-lifecycle CPU/GPU costs, no affordable powered design is established for G1(a) trivia or G1(b) finished-thought coding, and no ready Step 0 candidate was identified for G2 or G3 among reviewed work.

# Gate 0A: read-only feasibility, GPU timing, and review-budget audit

**Status: stop spending (`0` model runs, `0` fetches, `0` leases).**
No disposable offline code-execution grader is built or cleared, the GPU runner remains uncleared (`gap = 0.07910 > 0.05` in `taught-back-stock-taught`, with `diagnosis` listing position `[2495]`), and no affordable powered design is established. **G1–G3 stay open**; G4 (`r2b4`) remains frozen and Gate 0B (46 WGSL commits) remains deferred.

- **Gamma pin:** `origin/main` `609d3f70bfee7d5cf8aaf35ff1c150c7fcaed883`
- **Calculator:** [gate0a_calc.py](gate0a_calc.py) (zero external dependencies; verifies the SHA-256 of [gpu-answers.jsonl](../lora_function/evidence/gpu-answers.jsonl) before computing tables).

## 1. GPU parity (`LIMIT = 0.05` intact) and measured timings

### Parity: uncleared

From [QUICK.md](../lora_function/QUICK.md) and [gpu-answers.jsonl](../lora_function/evidence/gpu-answers.jsonl) (SHA-256 `008ff38a9feb81917a31e65ad9b9f9cb05d0756e5b6ca457dbd543682ccb7d2c`):

| Record (`part`) | Item | Tokens | `gap` | `LIMIT` | `over_limit` | `tokens_differ` | Result |
| --- | --- | ---: | ---: | ---: | --- | ---: | --- |
| `taught-back-stock-taught` (rule 3, 3 lanes) | `long-2` | 2,854 | **0.07910** | 0.05 | (see `diagnosis`: `[2495]`) | 0 | **FAILED** |
| `diagnosis` (`steps` vs `rocm` / `python3` / `rocmshort-1`) | `long-2` | 2,854 | 0.07910 / 0.09742 / 0.11356 | 0.05 | `[2495]` | — | over limit |
| `diagnosis` (`rocm` vs `gpu` / `python3` vs `gpu`) | `long-2` | 2,854 | 0.10042 / 0.11874 | 0.05 | `[2495]` | — | over limit |
| `diagnosis` (`rocm` vs `python3` CPU builds; `python3` vs `python3short-1`) | `long-2` | 2,854 | 0.01832 / 0.05186 | 0.05 | `[]` / `[2495]` | — | unresolved |

`0.05` is kept intact and `tokens_differ = 0` does not clear the GPU. All GPU timings below are **hypothetical-if-cleared**.

### Untaped (`ran`) vs taped (`taped`) timings and matched CPU/GPU ratios

| Workload (`gpu-answers.jsonl`) | GPU `ran` (s) | GPU `taped` (s) | Tape overhead | `steps` | `asked` | `once` | `ran` s/(step+asked) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `lora-wide-12` (12 lanes, short) | 129.8 | 139.3 | +7.32% | 1,943 | 277 | 1,211 | 0.0585 |
| `lora-wide-4` (4 lanes, short) | 216.1 | 226.7 | +4.91% | 1,943 | 277 | 1,211 | 0.0973 |
| `stock-shown-4` (`few4`, 4 lanes, 8 Qs) | 73.4 | 75.0 | +2.18% | 497 | 300 | 547 | 0.0921 |
| `stock-shown-3` (`few4`, 3 lanes, 8 Qs) | 97.6 | 101.3 | +3.79% | 497 | 300 | 547 | 0.1225 |
| `stock-taught-3` (3 lanes, thought, 3 Qs) | 313.8 | 322.9 | +2.90% | 2,382 | 59 | 1,741 | 0.1286 |
| `lora-far-3` (3 lanes, window 4641, 3 Qs) | 157.9 | 160.7 | +1.77% | 628 | 39 | 2,072 | 0.2367 |
| `stock-far-3` (3 lanes, thought 4450, 3 Qs) | 659.4 | 693.3 | +5.14% | 3,298 | 39 | 2,072 | 0.1976 |

Matched CPU vs GPU pairs (all four taped ratios span **2.62x–4.41x**):

| Matched pair (`gpu-answers.jsonl`) | CPU `taped` (s) | GPU `ran` (s) | GPU `taped` (s) | `taped / taped` | `CPU taped / GPU ran` |
| --- | ---: | ---: | ---: | ---: | ---: |
| `stock-shown` (`few4`, 4 lanes, 2,985 tok, 8 Qs) | 319.9 | 73.4 | 75.0 | **4.27x** | 4.36x |
| `stock-taught` (3 lanes, long opening + thought, 3 Qs) | 845.0 | 313.8 | 322.9 | **2.62x** | 2.69x |
| `lora-far` (3 lanes, window 4641, 3 Qs) | 641.6 | 157.9 | 160.7 | **3.99x** | 4.06x |
| `stock-far` (3 lanes, thought 4450 tok, 3 Qs) | 3,060.6 | 659.4 | 693.3 | **4.41x** | 4.64x |

**Exclusions and unmeasured inputs (`feasibility unknown`):**
- `Bench.alone` ([device_answers.py](../lora_function/device_answers.py)) times only `shared.serve(...)` and excludes model loading (`150 s` measured on CPU in [closed_thoughts/PLAN.md](../closed_thoughts/PLAN.md); GPU load + HIPRTC compile is unmeasured separately and treated as a `>= 150 s` planning assumption), prompt prep, `shared.qualify`/`warm`, replay (`--again`), calibration, and marking.
- [record.py](record.py)'s extra two early output-head projections (`pass1`, `pass2`) and `states.f16` host copy (`73,728 B`/answer; full per-token f16 tape `4,608 B`/token) are unmeasured on GPU; priced with a `+0%` to `+20%` sensitivity band.
- In `run4-room` at 4,641 positions, the tested 3–4 lanes recorded `30.56–32.52 GB` allocated and `31.55–33.56 GB` reserved (decimal `GB`, matching `quick.py`/`device_answers.py`; `device.py` pre-allocates full-window cache at `393,216 B`/pos/lane); this shows 3–4 lanes fit, not a hard maximum for stock or `record.py`.

## 2. Direct review-budget sensitivity (no "exact N from AUC")

AUC change alone doesn't determine extra catches at $K$ (for example, two 20-case rankings can score `.65` vs `.68` AUC while catching 3 vs 5 errors in 5 reviews). All rows below are **illustrative scenarios**, not AUC upper bounds and not existing written gates.

### Policy P1: independent 4-answer blocks (exact McNemar sign test vs zero gain)

Review top 1 of each 4-answer block (`K = N / 4`), testing **$H_0$: zero gain** ($p_{10} = p_{01}$) against **one fixed rival** at one-sided $\alpha = 0.05$. The 80% confirmation sizes below are **conditional on reaching confirmation and on the assumed discordances**. `DEFF = 1 + (m - 1) * rho` illustrates family/subject/repo clustering:

| Illustrative paired scenario | Net $\Delta C$ (% of $K$) | Power vs zero `N=200` | Power vs zero `N=400` | Power vs zero `N=800` | 80% vs zero `N` (indep.) | `DEFF=1.5` | `DEFF=2.5` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `+2%` of $K$ (`p10=0.07, p01=0.05`) | +2.0% | 4.0% | 8.6% | 15.4% | **7,760** | 11,640 | 19,400 |
| `+3%` of $K$ (`p10=0.08, p01=0.05`) | +3.0% | 6.1% | 13.8% | 25.8% | **3,792** | 5,688 | 9,480 |
| `+4%` of $K$ (`p10=0.09, p01=0.05`) | +4.0% | 8.8% | 20.3% | 38.3% | **2,324** | 3,486 | 5,810 |
| `+5%` of $K$ (`p10=0.10, p01=0.05`) | +5.0% | 12.0% | 27.7% | 51.4% | **1,592** | 2,388 | 3,980 |
| `AUDIT.md` coding low (`0.20 vs 0.10`) | +10.0% | 27.8% | 51.5% | 80.3% | **796** | 1,194 | 1,990 |
| `+10%` of $K$ (`p10=0.15, p01=0.05`) | +10.0% | 34.8% | 67.5% | 93.2% | **536** | 804 | 1,340 |
| `AUDIT.md` coding high (`0.25 vs 0.05`) | +20.0% | 80.7% | 98.4% | 100.0% | **200** | 300 | 500 |

- **Zero-gain power vs minimum-effect floor:** At `p10=0.08, p01=0.05`, `N = 3,792` (`M = 948`) gives `0.80034` power against zero (`N = 3,600` gives `0.78070`), whereas the probability of merely reaching a `+4% K` floor (`>= 38` of `948` blocks) is only **`0.20602`** before significance (`0.21475` at `N = 3,600`). Power against zero must not be conflated with clearing a minimum-effect floor.

### Policy P2: global top-$K$ review (`K = floor(0.25 * N)`) exact overlap bound

Policy P1's independent-block sign test does not cover global top-$K$ rank coupling (P2 power is a separate question and is not claimed to be uniformly lower than P1). For review sets $R_{\text{new}}, R_{\text{ord}}$ of size $K$ and error set $\mathcal{E}$ of size $E$, distinguish:
- **Total review-set overlap:** $O_{\text{set}} = |R_{\text{new}} \cap R_{\text{ord}}| \in [O_{\text{err}}, K]$ (includes shared non-errors),
- **Shared error catches:** $O_{\text{err}} = |R_{\text{new}} \cap R_{\text{ord}} \cap \mathcal{E}| \in [0, B]$ where $B = |R_{\text{ord}} \cap \mathcal{E}|$.

Unique new catches satisfy $U_{\text{new}} \le \min(E - B,\; K - O_{\text{set}})$, so net extra catches satisfy:
$$\Delta C = (O_{\text{err}} + U_{\text{new}}) - B \le \min(E - B,\; K - O_{\text{set}}) - (B - O_{\text{err}}).$$

Selected `N = 400, K = 100` rows from `gate0a_calc.py` (sweeping both $O_{\text{set}} > B$ and $O_{\text{err}} \le B$):

| $\pi$ | $E$ | $B$ | $O_{\text{err}}$ | $O_{\text{set}}$ | $\min(E-B,\; K-O_{\text{set}})$ | Net ceiling $\Delta C_{\max}$ | Clears `+10`? | Clears `+4`? |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- |
| 20% | 80 | 56 | 56 | 78 | 22 | 22 | yes | yes |
| 20% | 80 | 56 | 56 | 91 | 9 | **9** | **no** | yes |
| 20% | 80 | 56 | 48 | 83 | 17 | **9** | **no** | yes |
| 20% | 80 | 68 | 68 | 94 | 6 | **6** | **no** | yes |
| 20% | 80 | 68 | 58 | 74 | 12 | **2** | **no** | **no** |
| 35% | 140 | 70 | 70 | 85 | 15 | 15 | yes | yes |
| 35% | 140 | 70 | 70 | 94 | 6 | **6** | **no** | yes |
| 35% | 140 | 70 | 60 | 84 | 16 | **6** | **no** | yes |

High shared non-errors ($O_{\text{set}} > B$) compress $K - O_{\text{set}}$ directly, while dropped baseline catches ($B - O_{\text{err}} > 0$) subtract directly from the net ceiling.

## 3. Candidate evaluations

### G1(a): facts from memory (trivia, answered at once) — `STOP`

- **Assumptions & unknowns (`feasibility unknown`):** Trivia workload is **assumed** at 55 per-item steps/Q (unmeasured; ~15 read-alone + ~14 decode + ~26 `ASK`). CPU step rate (`0.1570 s/step`) is derived from [RESULT.md](RESULT.md)'s measured `37,203 + 21,581 + 27,991 = 86,775` per-item steps plus `43,795` shared reads in `4.4 h` on 12 lanes (minus `150 s` load and shared reads at `0.0471 s/tok`). Inkling's trivia error rate $\pi$, calibrated ordinary+text baseline $B$, and overlaps $(O_{\text{set}}, O_{\text{err}})$ are unmeasured.
- **Full-lifecycle cost (disjoint splits, per-split load + 16-item replay + 60 s cal/mark; note [GOALS.md](../README.md#project-goals) says *"usually 30 to 60 minutes"* as a guideline, not a hard cutoff proved by estimates):**

| Stage | `N` | Splits loaded | Cleared CPU | Hypothetical GPU (opt / +20% head) | States storage |
| --- | ---: | ---: | ---: | ---: | ---: |
| Screen (`K=100`) | 400 | 1 | 62.1 min | 26.9 / 31.5 min | 28.1 MiB |
| Expanded screen (`K=200`) | 800 | 1 | 119.7 min | 49.9 / 59.1 min | 56.2 MiB |
| Probe train/fit split | 1,500 | 1 | 220.4 min (3.67 h) | 90.2 / 107.4 min | 105.5 MiB |
| Confirmation (illustrative `+3% K` vs zero) | 3,792 | 1 | 550.4 min (9.17 h) | 222.0 / 265.6 min | 266.6 MiB |
| **3-split lifecycle sum** (`1,500+400+3,792`) | **5,692** | **3** | **832.9 min (13.88 h)** | **339.1 / 404.5 min (5.65 / 6.74 h)** | **400.2 MiB** |

- **Why stopped:** GPU is uncleared; on cleared CPU a 400-Q screen takes ~1 h while giving low power (`13.8%` vs zero at illustrative `+3% K`, `27.7%` at `+5% K`); and an 80%-powered 3-split lifecycle requires `~13.9 h` CPU (or `~5.7–6.7 h` hypothetical GPU) before subject clustering or minimum-effect floors.

### G1(b): finished-thought coding / MBPP — `BLOCKED`

- **Hard blocker — no built or cleared disposable offline code-execution grader (corrected 2026-12-29):** The first check covered two machines. A wider one found hardware that could host a disposable grader. None is built or cleared. Containers share the host's kernel, so they don't meet [AUDIT.md](AUDIT.md)'s requirement (*"disposable machine without network, host files or credentials"*) by themselves. The gate and the cost blocker are unchanged.
- **Unmeasured inputs (`feasibility unknown`):** Stock Inkling's finished-thought silent-miss rate on MBPP (excluding open syntax/compile/exception misses), baseline $B$, overlaps $(O_{\text{set}}, O_{\text{err}})$, and GPU `record.py` overhead.
- **Supply check (MBPP = 974 tasks):** Disjoint capacity depends on both net gain and discordance — both illustrative MBPP rows below have the same net gain (`+10% K`) with different discordance: at `0.15 vs 0.05`, confirmation needs `536` independent tasks (leaving `238` after a `200`-task screen), whereas at `0.20 vs 0.10`, confirmation (`796`) plus a `200`-task screen already exceeds `974` before any probe-training split or clustering.
- **Cost ledger (omits probe-training split cost and grader setup cost):** Compact MBPP uses [AUDIT.md](AUDIT.md)'s `97.2 s/Q` CPU (`5.4 h / 200` before load/replay/mark); real commits separate `150 s` load from [small_changes/FROZEN.md](../small_changes/FROZEN.md)'s `6,242 s` for 10 requests (`609.2 s/Q` excl. load):

| Regime & Stage (excl. probe train & sandbox setup) | `N` | Cleared CPU | Hypothetical GPU (`4.41x` / `2.62x`) | Pooled states / Full tape |
| --- | ---: | ---: | ---: | ---: |
| Compact MBPP screen (`AUDIT.md` cap) | 200 | **5.75 h** | **1.42 / 2.29 h** | 14.1 MiB / 0.64 GiB |
| Compact MBPP confirm (`0.15 vs 0.05`, indep.) | 536 | **15.01 h** | **3.67 / 5.94 h** | 37.7 MiB / 1.73 GiB |
| Compact MBPP confirm (`0.20 vs 0.10`, indep.) | 796 | **22.17 h** | **5.40 / 8.76 h** | 56.0 MiB / 2.56 GiB |
| Real repo commits screen (`small_changes`) | 44 | **8.77 h** | **2.07 / 3.41 h** | 3.1 MiB / 0.88 GiB |
| Real repo commits confirm (optimistic) | 325 | **56.71 h** | **13.24 / 21.95 h** | 22.9 MiB / 6.51 GiB |

### G2 and G3 check (bounded to reviewed work)

- **G2 (Intervention):** No qualifying comparison was identified among published records in [second_model/AUDIT.md](../second_model/AUDIT.md) (`helper_screen` thinking `0.0%–0.4%`, Spider SQL `3.8%`, `consultation` `3.8%`, [house_rules/RESULT.md](../house_rules/RESULT.md#L37) `0%` accuracy headroom, `wgsl/prompts` at most `5/64 = 7.8%` over a thought, and `wgsl/programs` at most `1/32` over compiler routing with `>= 4` calls and at most `3/32` below that; note the yes/no sets did not measure thought, and requiring room `>= 2x` target lead is a heuristic).
- **G3 (Learning):** [house_rules/G3-SCREEN.md](../house_rules/G3-SCREEN.md) stopped one rulebook screen at Step 0 (`23.06/32` vs stop at `20`), and [NOT_RUN.md](../NOT_RUN.md) closed two earlier designs and records the `lesson_removal/report.json` single-omission ceiling (`104 + 10 = 114/160` vs `120` retrieval / `128` full history on that plain advisory reader only); no ready corpus and comparison was found among published records.

## 4. Conclusion

No disposable offline code-execution grader is built or cleared, the GPU runner remains uncleared (`0.07910 > 0.05` in `taught-back-stock-taught`, with `diagnosis` listing `[2495]`), and no affordable powered design is established for G1(a) or G1(b). **G1–G3 stay open with zero model compute spent**; G4 remains frozen and Gate 0B deferred.
