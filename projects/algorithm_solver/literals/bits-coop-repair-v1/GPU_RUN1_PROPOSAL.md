# Frozen Proposal: First GPU Run (`bits-coop-repair-v1`, Run 1)

Date: 2026-11-29 (UTC)
Status: **FROZEN PRE-APPROVAL — ZERO GPU RESERVED (`jupiter` NOT leased), ZERO WEIGHTS DOWNLOADED, EXP 3 REASSIGNMENT OFF.**
Machine-readable contract: [`gpu_run1_spec.json`](gpu_run1_spec.json) (benchmark pinned at `tasks_sha256 = 4403825759a713b2828b30a8128332798ec332ce9f67d6b36d86ce35e002268c`).

---

## 1. Exact Frozen Comparison Matrix

All arms execute under identical fail-closed Model-A / Model-B isolation (`verifier.py`), identical task draws, hard integer wire serialization at evaluation (`wire_codec.py`), independent subprocess executable verification, and **matched total training compute** across every trainable arm (zero-shot typed baselines are also logged separately for reference). Pretrained vocabularies remain intact on both models.

| Arm | Channel | Payload Bits | Framing Bits | Padding Bits | Total Wire Bits | Trainable (Matched Compute) | Role |
| --- | --- | ---: | ---: | ---: | ---: | --- | --- |
| `silence_0b` | `silence` | 0 | 0 | 0 | **0** | No | B-unaided static-prerequisites floor |
| `typed_record_10b` | `typed_record_deterministic_10b` | 10 | 0 | 6 | **16** | Yes | Strongest fixed-code / zero-omission baseline |
| `typed_fact_set_20b` | `typed_fact_set` | <=15 | 3 | <=6 | **<=24** | Yes | Strongest canonical sorted/deduped typed-fact baseline |
| `concise_text_24b` | `concise_text_utf8` | <=16 | 8 | 0 | **<=24** | Yes | Wire-matched 1B-framed concise UTF-8 text baseline |
| `learned_5x16_20b` | `fixed_5x16` | **20** | **0** | **4** | **24** | Yes | Learned discrete channel (`5 x 16-way = 1,048,576` msgs) |
| `learned_4x32_20b` | `fixed_4x32` | **20** | **0** | **4** | **24** | Yes | Learned discrete channel (`4 x 32-way = 1,048,576` msgs) |

*(An unconstrained concise UTF-8 text reference may also be logged separately alongside its actual transmitted framing + payload bits, never conflated with the 24-bit wire-matched arm.)*

---

## 2. Split Hygiene, Causal Shuffle Controls, and Decision Gate

- **Training split ONLY:** `dev` (`6` families: `range_clamp`, `parser_delim`, `rate_bucket`, `interval_merge`, `ring_window`, `version_cmp`; any dev-only synthetic augmentation stays strictly within those 6 families).
- **Untouched primary evaluation split:** `family_holdout` (`6` untouched families: `retry_backoff`, `cache_evict`, `url_query`, `ledger_batch`, `text_wrap`, `cron_step` — `90` tasks: **`84` `trace_disambiguated` non-singleton + `6` `b_unaided_solvable` singleton**). `compositional_holdout` (`13` tasks) is reported separately.
- **Mandatory shuffle controls on every active arm (incorporating [`SHUFFLE_AUDIT.md`](SHUFFLE_AUDIT.md)):**
  1. Matched `(receiver_context, message_shape)` index derangement (`require_payload_change=False`), AND
  2. Matched `(receiver_context, message_shape)` **payload-changed** shuffle (`require_payload_change=True`, enforcing `src_wire_bytes != dst_wire_bytes` on all `168/168` non-singleton cases).
  - Singleton strata (`12` `b_unaided_solvable`) are ALWAYS reported separately from non-singleton shuffled strata (`168` `trace_disambiguated`).
- **Scoring & stop rules:**
  - Every refusal, timeout, invalid wire packet, syntax error, and wrong patch stays in the denominator.
  - Separate clocks recorded for `train_seconds`, `sender_ms`, `receiver_ms`, and `verify_ms`.
  - Any `(arm, seed)` hitting the hard GPU-time cap is recorded as budget-exhausted (no silent retries or cap extensions).
  - **Primary win criterion (required to unlock Exp 3):** On `family_holdout` `trace_disambiguated` tasks (`84` non-singleton cases across `6` untouched families), `learned_5x16_20b` or `learned_4x32_20b` must achieve family-level paired bootstrap `ci95_low > +0.03` (clearing the `3 pp` equivalence margin) against **both** `typed_record_10b` and `typed_fact_set_20b` at `<= 24` total wire bits and matched total compute, AND drop by `>= 25 pp` under the payload-changed matched shuffle.
  - **Dynamic slot reassignment (Exp 3, [`dynamic_episode.py`](dynamic_episode.py)):** **STRICTLY OFF** during Run 1; remains locked until a fixed learned channel clears the primary win criterion above.

---

## 3. Single Approval Request (3 Parameters Needed Before Reserving `jupiter`)

Everything above is frozen. To unlock Run 1 (and only then check cached weights / reserve `jupiter`), please confirm these three parameters:

1. **Model pair (Model A + Model B, pretrained vocabularies intact):**
   - *Recommended:* `Qwen/Qwen2.5-Coder-1.5B-Instruct` (A) + `Qwen/Qwen2.5-Coder-1.5B-Instruct` (B) with LoRA + discrete bottleneck head (fast on 1 GPU, strong Python code/trace comprehension).
   - *Alternatives:* `Qwen/Qwen2.5-Coder-3B-Instruct` pair, or `google/gemma-3-1b-it` / `google/gemma-3-4b-it` pair (preferring weights already cached locally on `jupiter`).
2. **Seeds (paired across all trainable arms on identical draws):**
   - *Recommended:* `3` seeds `[101, 202, 303]` (`5` trainable arms x `3` seeds = `15` matched runs, or `4` trainable arms x `3` seeds = `12` runs if `concise_text_24b` is zero-shot + matched fine-tuned).
3. **Hard GPU-time cap (wall-clock watchdog, zero retries):**
   - *Recommended:* **`12 min` per `(arm, seed)`** with a **`3.0 h` hard total GPU ceiling** (or a tighter **`8 min` per `(arm, seed)` / `2.0 h` total ceiling**).
