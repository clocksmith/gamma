# BITS Two-Agent Cooperative Repair Fixture (`bits-coop-repair-v1`)

**Status: Scaled 180-task CPU benchmark and model-agnostic evaluation harness complete and verified; model training NOT started (`0` GPU spend).**

Validates bit-exact serialization, strict Model-A / Model-B clue isolation, per-instance candidate
permutation (preventing slot-index memorization), executable wrong-repair rejection, exact
chromatic-number / Helly-failure boundaries, paired family-level bootstrap CIs, and
dynamic-reassignment break-even arithmetic before any model training begins.

## Files

- [`PREREGISTRATION.md`](PREREGISTRATION.doc.jsonl) — frozen experimental design, whole-symbol budgets,
  typed-summary + omission controls, paired scoring rules, and gated Exp 2 / Exp 3 stages.
- [`wire_codec.py`](wire_codec.py) — whole-symbol fixed-length codecs (`5x16`, `4x32`, `3x16`,
  `3x32`), canonically sorted & deduplicated typed-fact codec, deterministic 10-bit zero-omission
  record, concise UTF-8 text codec, and Exp 3 break-even calculator.
- [`tasks.py`](tasks.py) — 18-task core executable smoke fixture across 6 families.
- [`generate_benchmark.py`](generate_benchmark.py) — deterministic parameterized generator scaling
  to **180 executable tasks across 12 distinct families** (`6` dev families with compositional
  holdout regimes + `6` strictly held-out families), with per-instance `P0..P3` candidate
  permutation and unique canonical executable targets.
- [`verifier.py`](verifier.py) — fail-closed participant isolation views, isolated subprocess
  executable verifier, exact connected-component chromatic-number solver, and within-family
  shuffle control.
- [`eval_harness.py`](eval_harness.py) — model-agnostic two-agent evaluation harness supporting
  pluggable Model A / Model B adapters, exact wire-bit & compute accounting (including true `0`-bit
  silence, `5x16` vs `4x32`, typed facts, fixed 10b record, concise text, dev-memorizer control,
  and exact context+shape-matched shuffle), and family-level paired bootstrap confidence intervals
  against the predeclared `3 pp` equivalence margin.
- [`dynamic_episode.py`](dynamic_episode.py) — gated Exp 3 forked-pair dynamic-slot-reassignment
  episode harness comparing fixed-meaning vs `<DEF>`/`ACK(epoch_mod_16)` dynamic reassignment from
  the same starting checkpoint with fail-closed activation boundaries and full teaching/dud billing
  (**stays OFF until a fixed learned channel clears the Run 1 holdout gate**).
- [`audit_shuffle.py`](audit_shuffle.py), [`SHUFFLE_AUDIT.md`](SHUFFLE_AUDIT.doc.jsonl),
  [`shuffle_audit_receipt.json`](shuffle_audit_receipt.json) — per-case CPU forensic audit
  decomposing `67/180` index-shuffled passes (`12` singletons + `54` same-payload collisions + `1`
  tie-break + `0` non-canonical passes) vs strict payload-changed matched shuffling (`12–16/180`).
- [`GPU_RUN1_PROPOSAL.md`](GPU_RUN1_PROPOSAL.doc.jsonl), [`gpu_run1_spec.json`](gpu_run1_spec.json),
  [`SHA256SUMS-GPU-RUN1-SPEC`](SHA256SUMS-GPU-RUN1-SPEC) — frozen first GPU run specification
  (`5x16` vs `4x32` at `20` payload / `24` wire bits against `typed_record_10b`,
  `typed_fact_set_20b`, `concise_text_24b`, and `silence_0b` on untouched families; awaiting model
  pair, seeds, and hard GPU-time cap; `jupiter` NOT reserved).
- [`test_coop_repair_fixture.py`](test_coop_repair_fixture.py) — full CPU unit and end-to-end
  verification suite.

## Run CPU Fixture & Harness Verification

```bash
python3 -I projects/algorithm_solver/literals/bits-coop-repair-v1/test_coop_repair_fixture.py
python3 -I projects/algorithm_solver/literals/bits-coop-repair-v1/eval_harness.py --verify-unique
```
