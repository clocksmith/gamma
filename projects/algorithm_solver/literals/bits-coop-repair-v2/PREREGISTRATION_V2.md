# Pre-Registration: Leak-Free Paired Cooperative Repair (`bits-coop-repair-v2`)

Date: 2026-11-29 (UTC)
Status: **CPU BENCHMARK, RECEIVER-ONLY AUDIT, AND BAYES CEILINGS VERIFIED (`$0` GPU SPEND). JUPITER UNRESERVED; MODEL PAIR & SEEDS PENDING; EXP 3 REASSIGNMENT OFF.**
Lineage: Preserves [`../bits-coop-repair-v1/`](../bits-coop-repair-v1/) completely untouched (`v1` recommended GPU cap = **0** due to zero headroom against `typed_fact_set_20b` (`84/84` on `family_holdout`) and receiver-visible `task_id` leakage).

---

## 1. Single Predeclared Claim (Picked in Advance)

**Claim A — More verified repairs at equal transmitted wire cost (`<= 24` total wire bits; `20` payload bits for `5x16` and `4x32` with actual framing and padding counted) and matched total compute on strictly untouched problem families.**

*(We explicitly do NOT mix Claim A with Claim B "equal accuracy in fewer bits", because the fixed typed record already costs only `16` wire bits while `5x16` and `4x32` cost `24` wire bits.)*

---

## 2. Structural Corrections Over `v1` (Verified Fail-Closed on CPU)

1. **Scorer-only `task_id` and `group_id` (`verifier_v2.py`):** Neither `task_id` nor `group_id` ever enters `sender_view` or `receiver_view`. Candidate patches expose `{patch_id, code}` ONLY (zero English `prereq_tags` spoilers).
2. **Byte-identical pre-message receiver input across every paired group (`verify_paired_receiver_identity`):** Every `trace_disambiguated` case belongs to a balanced 4-way paired group (`48` groups x `4` cases = `192` tasks: `96` `dev` + `96` untouched `family_holdout`). All 4 cases in a group present the **exact same SHA-256 byte-for-byte `receiver_pre_message_view`** while requiring 4 distinct canonical passing patches (`{P0, P1, P2, P3}` bijection), whereas candidate order `P0..P3` is permuted across groups to prevent slot-index memorization.
3. **Adversarial receiver-only (`0`-bit silence) ceiling proven mathematically and empirically (`cpu_v2_audit_receipt.json`):**
   - `silence_0b_refuse`: **`0/192` (`0.0%`)**
   - `silence_0b_always_P0`: **`48/192` (`25.0%` dev, `25.0%` holdout)**
   - `silence_0b_token_overlap_adv` (exact `v1` word-matching attack): **`48/192` (`25.0%` dev, `25.0%` holdout)**
   - `silence_0b_bayes_optimal_adv` (unrestricted receiver-only oracle on pre-message view): **`48/192` (`25.0%` dev, `25.0%` holdout)**
   - Singleton `b_unaided_sanity` items (`12` total: `6` dev, `6` holdout) are reported in a strictly separate column and excluded from primary Claim A scoring.
4. **Verified non-strawman headroom on untouched `family_holdout` (`96` `trace_disambiguated` tasks, `6` families, $\chi(G_f) = 4$):**
   - `silence_0b` Bayes ceiling: **`24/96` (`25.0%`)** -> `75.0 pp` headroom.
   - `typed_record_10b` (`10` payload / `0` frame / `6` pad = `16` wire bits) & `typed_fact_set_20b` (`15` payload / `3` frame / `6` pad = `24` wire bits) exact Bayes ceiling: **`48/96` (`50.0%`)** -> **`50.0 pp` headroom**.
   - `typed_extended_16b` (`16` payload / `0` frame / `0` pad = `16` wire bits; strongest 6-field domain-general fixed code) exact Bayes ceiling: **`60/96` (`62.5%`)** -> **`37.5 pp` headroom**.
   - `fixed_5x16_20b` & `fixed_4x32_20b` (`20` payload / `0` frame / `4` pad = `24` wire bits) oracle feasibility: **`96/96` (`100.0%`)**.
   - Payload-changed matched pre-message shuffle (`fixed_5x16_20b_shuffled_payload`, `0` pre-message or shape mismatches, `0` same-payload collisions): **`0/192` (`0.0%`)** on primary `trace_disambiguated` (`12/12` singletons reported separately).

---

## 3. Frozen Comparison Matrix & Win Gate (Pending Future Approval)

| Arm | Channel | Payload | Framing | Padding | Total Wire Bits | Primary `family_holdout` Ceiling (`96` tasks) |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| `silence_0b` | `silence` | 0 | 0 | 0 | **0** | `25.0%` (`24/96`) |
| `typed_record_10b` | `typed_record_10b` | 10 | 0 | 6 | **16** | `50.0%` (`48/96`) |
| `typed_fact_set_20b` | `typed_fact_set` | <=15 | 3 | <=6 | **<=24** | `50.0%` (`48/96`) |
| `typed_extended_16b` | `typed_extended_16b` | 16 | 0 | 0 | **16** | `62.5%` (`60/96`) |
| `concise_text_24b` | `concise_text_utf8` | <=16 | 8 | 0 | **<=24** | empirical (`<=24` wire bits) |
| `learned_5x16_20b` | `fixed_5x16` | **20** | **0** | **4** | **24** | `100.0%` (`96/96`) |
| `learned_4x32_20b` | `fixed_4x32` | **20** | **0** | **4** | **24** | `100.0%` (`96/96`) |

- **Win gate for Claim A (and prerequisite to ever unlock Exp 3 dynamic reassignment):** On untouched `family_holdout` `trace_disambiguated` (`96` tasks across `6` families), `learned_5x16_20b` or `learned_4x32_20b` (pretrained vocabularies intact, hard integer symbols at eval, matched total compute across all trainable baselines) must achieve family-level paired bootstrap `ci95_low > +0.03` above **all** fixed typed baselines (`typed_extended_16b`, `typed_record_10b`, `typed_fact_set_20b`) AND drop by `>= 25 pp` under payload-changed matched pre-message shuffle (`0` non-canonical passing patches; every failure/refusal/timeout kept in denominator; budget exhaustion stops with no retry).
- **Status:** `jupiter` NOT reserved; model pair, seeds, and hard GPU-time cap remain open until explicitly requested.
