# Option B Scorer, Primary Channel, and Comparison Freeze (`bits-coop-repair-harness`)

Amended 2026-11-30 (UTC)
Status: **FROZEN ON CPU BEFORE INDEPENDENT HOLDOUT AUTHORING (`$0` GPU spend; `jupiter` parked; zero holdout families authored).**
This revision supersedes the [initial scorer and receipt](https://github.com/clocksmith/gamma/tree/786c09d1c/projects/algorithm_solver/literals/bits-coop-repair-harness).
Integrity manifest: [`SHA256SUMS-OPTION-B-SCORER-FREEZE`](SHA256SUMS-OPTION-B-SCORER-FREEZE).

---

## 1. Locked Scientific Claim and Channel Allocation

- **Primary Scientific Claim (Option B):** Unseen compositional and parameterized repair synthesis — whether two models communicating through **`20` payload bits in `3` serialized bytes** produce a verified executed repair on an unfamiliar problem more often than the best hand-designed message under matched execution tools, wall-clock horizon, wire allowance, and verifier calls.
- **Primary Channel (Locked):** **`sym_5x16_wire24b`** — five 16-way symbols (`5 x 4 = 20` payload bits + `4`-bit pinned channel header = `3` serialized bytes = `24` wire bits; strictly `$2^{20}$` codewords).
- **Secondary Comparison (Locked):** **`sym_4x32_wire24b`** — four 32-way symbols (`4 x 5 = 20` payload bits + `4`-bit pinned channel header = `3` serialized bytes = `24` wire bits; strictly `$2^{20}$` codewords). Any joint win claim across both arities requires Holm-Bonferroni correction; `5x16` is the sole primary hypothesis otherwise.
- **Wire-Masking Equivalence Across All Compared Arms:** Every compared non-silence arm (`typed_direct_op_operands_20b`, `typed_witness_exec_20b`, `sym_5x16_wire24b`, `sym_4x32_wire24b`) uses a pinned `ChannelSpec` with `exact_byte_len == 3`, `framing_bits == 4` (pinned 4-bit `channel_tag` enforced in `validate_wire_packet`), and `payload_bits == 20`. No byte-packed baseline receives extra payload bits beyond `$2^{20}$`.
- **Rung 4 Reassignment Lock:** Remains **LOCKED OFF** (`Rung4LockedError` in [`rung4_locked_harness.py`](rung4_locked_harness.py)) until Rung 3 is earned on fresh sealed holdout families.

---

## 2. Frozen Scorer Enforcements (`budget_runner.py`, `channels.py`, `prompt_isolation.py`, `shuffle_controls.py`)

1. **Late-Completion Deadline Enforcement (701aee223 Regression Fixed):**
   - [`budget_runner.py`](budget_runner.py) accepts an injectable monotonic `clock_fn`, passes live remaining wall time (`tools.remaining_wall_s()`) into every sender and receiver intermediate execution-tool loop, passes `deadline_s = max_total_wall_s - charged_wall_s` into the executable verifier, refuses to start execution/verification when `remaining <= 0`, and re-checks `charged_wall_s > max_total_wall_s` **after** sender, receiver, and verification.
   - Any late completion is rejected as `passed = False` (`BUDGET_EXHAUSTED_WALL_LATE_SENDER|RECEIVER|VERIFIER`) in the full denominator.
   - Permanent regression test: `test_late_completion_deadline_rejection_regression` in [`test_hardened_harness.py`](test_hardened_harness.py) (`1.0 s` budget + `1.25 s` controlled-clock verifier -> `0/1`; intermediate receiver tool loop halts at `remaining <= 0` and never spawns verifier).
2. **Serialized-Byte Wire Cost & Canonical Rejection:**
   - Wire cost is derived strictly from `len(wire_bytes) * 8`; noncanonical packets (wrong tag, wrong byte count, non-zero padding bits, out-of-range symbols) fail in the full denominator.
3. **Rendered-Prompt Isolation, Per-Case Session Reset, and Label-Independent Dispatch:**
   - Leak assertions inspect rendered prompt strings (`task_id`, `group_id`, `failing_trace`, `reference_source`, `candidates`); sender resets (including retries) and receiver resets count toward the corresponding phase and the whole arm deadline. A reset that consumes the remaining time prevents inference and verification; `run_stateless_session_canary` catches hidden cross-case state; dispatch order is randomized solely from `dispatch_seed`.
4. **Dual Shuffle Controls (`0` Dropped Items):**
   - Every evaluation reports both `unconditional_within_context_permutation` and separately labeled `changed_payload_stress_test` with exact coverage, unavoidable collision count, whole-panel pass rate, non-singleton pass rate, and changed-subset pass rate.

---

## 3. Verified Option B Development Family Evidence (`pipeline_synth_dev`)

Source receipt: [`option_b_dev_audit_receipt.json`](option_b_dev_audit_receipt.json) (`128` `trace_disambiguated` + `16` `b_unaided_sanity` = `144` executable Python synthesis tasks; `0` multiple-choice candidates).

- **Constructive Executable `>= 12`-Bit Minimum Proof:** Under ONE byte-identical rendered B view (`pipeline_synth_dev_g00`, `filter_signal`), [`prove_12bit_minimum_4096_mutually_incompatible()`](option_b_dev_family.py) exhibits **`4,096 / 4,096` pairwise mutually incompatible executable repairs** (`distinct B views = 1`, conflict clique $K_{4096}$, $\chi(G) \ge 4,096$, strict $\ge 12$-bit minimum, `2`-bit oracle max pass rate `0.098%`, verified in `0.064 s`).
- **Within-Group Identity & Across-Group Variation:** `8/8` distinct rendered pre-message B views across `g00..g07`; `0` non-identical rendered views within any group.
- **Public development comparison (`allow_candidate_exec=True`, `60 s` wall cap, `200` verifier calls, `24` wire bits = `20` payload bits / `3` bytes):**

| Arm (`pipeline_synth_dev`) | Wire Bits (Payload) | Trace (`/128`) | Sanity (`/16`) | 1-Site (`/32`) | 2-Site (`/32`) | 4-Site Coupled (`/64`) | Notes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| `silence_0b` | `0.0` (`0b`) | `0/128` (0.0%) | `16/16` | `0/32` | `0/32` | `0/64` | Receiver-only floor |
| `typed_witness_exec_20b` | `24.0` (`20b`) | `20/128` (15.6%) | `15/16` | `20/32` | `0/32` | `0/64` | 20b output witness + sandbox |
| `typed_direct_op_operands_20b` | `24.0` (`20b`) | **`66/128` (51.6%)** | `16/16` | **`32/32`** | **`32/32`** | `2/64` | Strongest fair direct `(op, operands)` baseline |
| `pretrained_stub_5x16_primary` | `24.0` (`20b`) | `0/128` (0.0%) | `0/16` | `0/32` | `0/32` | `0/64` | Primary `5x16` CPU interface stub (`$0`) |
| `pretrained_stub_4x32_secondary` | `24.0` (`20b`) | `0/128` (0.0%) | `0/16` | `0/32` | `0/32` | `0/64` | Secondary `4x32` CPU interface stub (`$0`) |
| `fixed_coupled_5x16` | `24.0` (`20b`) | **`126/128` (98.4%)** | `16/16` | `32/32` | `32/32` | **`62/64`** | Fixed coupled codec |
| `fixed_indexed_coupled_5x16` | `24.0` (`20b`) | **`128/128`** | `16/16` | `32/32` | `32/32` | `64/64` | Fixed indexed codec |
| `fixed_coupled_4x32` | `24.0` (`20b`) | **`126/128` (98.4%)** | `16/16` | `32/32` | `32/32` | **`62/64`** | Fixed coupled codec |

The indexed fixed codec also solved **128/128** trace cases and **16/16** sanity cases. It enumerates the public development grammar and uses the same receiver as the 126/128 codec. Index construction counts toward setup. This fixture has zero additional correct repairs available at the primary budget.

- **Dual Shuffle Controls (`0` drops):** Unconditional non-singleton pass rate `5.5%` (`direct`) / `6.2%` (`joint`, matching `1/16 = 6.25%` chance); changed-payload stress test `0.0%` (`100.0%` coverage, `0` unavoidable collisions).
- **Development utility check:** Predicting channel invocation from rendered B instructions beat both `never_channel` (`16.00`) and `always_channel` (`30.16` direct / `90.16` joint), achieving `35.20` (direct) and `95.20` (joint).

---

## 4. Rung 2 / Rung 3 Criteria for Subsequent Independent Holdout Authoring

1. **Holdout Independence:** Fresh sealed holdout families (`>= 12` distinct unseen families for decisive cluster inference) must be authored strictly **after** this freeze commit, with distinct function semantics, candidate-free executable synthesis verification, byte-identical B views within each paired group, and constructive minimum-bit proofs (`>= 12` bits per group).
2. **Rung 2 Gate:** Learned/designed channel-gating rule must beat both `always_channel` and `never_channel` on realized net utility on the fresh sealed holdout.
3. **Rung 3 Gate:** Learned `5x16` pair must achieve more verified executed repairs within budget than the strongest fixed alternative (all required arms in [the frozen configuration](option_b_freeze_config.json), including the coupled and indexed fixed codecs) under identical execution tools, `20`-payload-bit / `3`-serialized-byte wire allowance, wall-clock horizon, and verifier calls, reported per family and per seed.
4. **Public `v2` Regression Preserved:** [`bits-coop-repair-v2`](../bits-coop-repair-v2/README.md) (`b0fc1fc65`) stays untouched as a public CPU regression (`oracle_1x4_wire8b_positive_control` = `96/96` in `2` payload / `8` wire bits).

Both fixed codecs and the learned pair receive the same public development material. Freeze code, fitted parameters and any tables before independent holdout authoring. Run each frozen arm on the same unfamiliar cases and report its per-family results, including unsupported inputs, timeouts and failures. The 12-bit bound applies to exact success on the stated construction. Learned communication still needs independent evidence for Rungs 2 and 3.
