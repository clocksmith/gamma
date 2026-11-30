# Asymmetric Option B Public Development Family (`asymmetric_context_dev`)

Date: 2026-11-29 (UTC)
Status: **Public CPU development family verified under the UNMODIFIED frozen Option B scorer (`SHA256SUMS-OPTION-B-SCORER-FREEZE` 100% intact; `jupiter` parked; `$0` GPU spend; sealed holdout deferred until review).**
Code & receipt: [`option_b_asymmetric_dev.py`](option_b_asymmetric_dev.py), [`option_b_asymmetric_baselines.py`](option_b_asymmetric_baselines.py), [`run_asymmetric_dev_audit.py`](run_asymmetric_dev_audit.py), [`asymmetric_dev_audit_receipt.json`](asymmetric_dev_audit_receipt.json), [`test_asymmetric_dev.py`](test_asymmetric_dev.py).

---

## 1. Structural Design (Fixing the `pipeline_synth_dev` Zero-Headroom Failure)

As documented in [`CORRECTION_PIPELINE_SYNTH_DEV.md`](CORRECTION_PIPELINE_SYNTH_DEV.md), `pipeline_synth_dev` was solved `128/128` (`1.49 s`) by [`pipeline_synth_fixed_128_baseline.py`](pipeline_synth_fixed_128_baseline.py) because both agents saw `buggy_source`, A saw the same inputs as the verifier, and the public rules published a `16`-bit coupled catalog.

`asymmetric_context_dev` removes all three shortcuts while keeping the frozen scorer (`budget_runner.py`, `channels.py`, `prompt_isolation.py`, `shuffle_controls.py`) bit-for-bit untouched:

1. **Only Receiver B sees the surrounding code:**
   - Sender A sees ONLY a uniform public black-box interface stub (`def run_pipeline(xs): ...`, identical across all 8 groups — no group-identifying `fn_name`!) and `16` case-specific runtime diagnostic observations `FAIL/PASS run_pipeline(xs_i): expected E_i, got G_i`.
   - Receiver B sees the complete surrounding Python module (`_pre_transform`, buggy `_mid_core`, `_post_transform`, `run_pipeline`), byte-identical within each group (`g00..g07`) and distinct across groups (`8/8` distinct rendered pre-message B views).
   - Enforced by `assert_asymmetric_visibility(task)` directly on rendered prompts (`0` surrounding-code leaks into A, `0` diagnostic-trace leaks into B).
2. **Verifier exercises strictly fresh inputs absent from A's trace:**
   - Every task enforces `set(diagnostic_inputs).isdisjoint(set(FRESH_VERIFIER_INPUTS))` (`16` case-specific runtime diagnostic lists vs `26` fresh unseen verifier test lists).
3. **Unindexable public repair grammar (`2^37` public triples) + constructive `>= 12`-bit minimum proof:**
   - Public rules specify a `24`-bit 3-stage `_mid_core(u)` grammar (`16,777,216` legal repairs) and a `13`-bit surrounding `(_pre_transform, _post_transform)` space (`8,192` wrappers) -> `37` public bits (`137.4 billion` triples), with NO published sub-manifold formula.
   - Constructive proof (`prove_asymmetric_12bit_minimum_on_fresh_inputs()`): under ONE byte-identical rendered B view (`asym_dev_g00`), **`4,096 / 4,096`** repairs are pairwise mutually incompatible strictly on the **`26` fresh verifier inputs** ($\chi(G) \ge 4,096$, strict `>= 12`-bit minimum, verified in `0.195 s`).
4. **Non-memorizing identifiability check:**
   - Purely from A's `16` disjoint diagnostic calls + B's surrounding code (zero access to `FRESH_VERIFIER_INPUTS`), fresh-verifier behavior is uniquely determined on **`28/32` (`87.5%`)** of 1-site tasks (among all `1,344` 1-site repairs) and **`61/64` (`95.3%`)** of 3-site tasks (among all `16,384` active 3-site repairs).

---

## 2. CPU Benchmark: Fair Fixed Public-Rule Encoders vs `5x16` Achievability

Every non-silence arm receives the identical public rules, `AllowedTools(allow_candidate_exec=True)`, strict `20` payload bits (`$2^{20}$` codewords) in `3` serialized bytes (`24` wire bits), `60 s` wall cap, and `200` verifier calls:

| Arm (`asymmetric_context_dev`, `128` Tasks) | Wire (Payload) | Wall (`s`) | Solved (`/128`) | 1-Site (`/32`) | 2-Site (`/32`) | 3-Site (`/64`) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `silence_0b` | `0.0b` (`0b`) | `0.08` | `0/128` (0.0%) | `0/32` | `0/32` | `0/64` |
| `fixed_public_rule_indexer_20b` | `24.0b` (`20b`) | `0.47` | `0/128` (0.0%) | `0/32` | `0/32` | `0/64` |
| `fixed_coordinate_free_summary_20b` | `24.0b` (`20b`) | `2.44` | `0/128` (0.0%) | `0/32` | `0/32` | `0/64` |
| `fixed_two_witness_20b` | `24.0b` (`20b`) | `0.49` | `2/128` (1.6%) | `2/32` | `0/32` | `0/64` |
| `fixed_witness_plus_delta_20b` | `24.0b` (`20b`) | `0.61` | `6/128` (4.7%) | `6/32` | `0/32` | `0/64` |
| **`fixed_single_witness_20b`** | `24.0b` (`20b`) | `0.69` | **`12/128` (9.4%)** | **`12/32`** | `0/32` | `0/64` |
| `asymmetric_slepian_wolf_5x16_positive_control` | `24.0b` (`20b`) | `0.06` | **`128/128` (100.0%)** | `32/32` | `32/32` | `64/64` |
| `asymmetric_slepian_wolf_4x32_positive_control` | `24.0b` (`20b`) | `0.06` | **`128/128` (100.0%)** | `32/32` | `32/32` | `64/64` |

- **Why fixed public-rule encoders cap out far below `100%`:**
  1. Direct public-rule indexing (`fixed_public_rule_indexer_20b`) faces `2^37` public `(pre, mid, post)` triples without seeing B's surrounding code (`0/128`).
  2. Raw `(x, y)` witness encoders (`fixed_single_witness_20b`, `fixed_two_witness_20b`, `fixed_witness_plus_delta_20b`) must spend `7-12` of their `20` payload bits naming arbitrary runtime input coordinates `x`, leaving single-point functional collisions (`6-19` distinct 1-site functions crossing the same point `(x, y)`) and massive 2-/3-site collisions on fresh `FRESH_VERIFIER_INPUTS` (`12/128 = 9.4%` strongest fixed baseline).
  3. Meanwhile, `asymmetric_slepian_wolf_5x16_positive_control` (`POSITIVE_CONTROL_NON_DEPLOYABLE`, strictly obeying the asymmetric prompt boundary — A sees zero B code, B sees zero A trace) confirms `128/128` (`100.0%`) fits in `sym_5x16_wire24b` (`+90.6 pp` headroom above the strongest tested fixed encoder; non-memorizing identifiability from A's 16 disjoint calls + B's code is `87.5%` on 1-site and `95.3%` on 3-site).
- **Dual Shuffle Controls (`0` drops):** `fixed_single_witness_20b` unconditional `0.8%` / stress `0.0%`; `asymmetric_slepian_wolf_5x16_positive_control` unconditional `6.2%` (exact `1/16 = 6.25%` chance) / stress `0.0%` (`100.0%` coverage, `0` unavoidable collisions).
- **Open Rung 2 Note:** No synthetic `SELF_CONTAINED_SPEC` marker is added to `asymmetric_context_dev`; predicting when communication pays on unfamiliar families without spoiler markers remains an open Rung 2 target to evaluate once a deployable learned/pretrained pair is tested.
