# BITS Two-Agent Cooperative Repair Fixture (`bits-coop-repair-v1`)

**Status: CPU fixture complete and verified; model training NOT started (`0` GPU spend).**

Validates bit-exact serialization, strict Model-A / Model-B clue isolation, executable wrong-repair
rejection, chromatic-number / Helly-failure boundaries, and dynamic-reassignment break-even
arithmetic before any model training begins.

## Files

- [`PREREGISTRATION.md`](PREREGISTRATION.md) — frozen experimental design, whole-symbol budgets,
  typed-summary + omission controls, paired scoring rules, and gated Exp 2 / Exp 3 stages.
- [`wire_codec.py`](wire_codec.py) — whole-symbol fixed-length codecs (`5x16`, `4x32`, `3x16`,
  `3x32`), canonically sorted & deduplicated typed-fact codec, deterministic 10-bit zero-omission
  record, concise UTF-8 text codec, and Exp 3 break-even calculator.
- [`tasks.py`](tasks.py) — 18 executable Python repair tasks across 6 families (4 dev families,
  compositional holdout, 2 strictly held-out families), mixing `b_unaided_solvable` and
  `trace_disambiguated` items with unique canonical executable targets.
- [`verifier.py`](verifier.py) — fail-closed participant isolation views, isolated subprocess
  executable verifier, exact chromatic-number solver, and within-family shuffle control.
- [`test_coop_repair_fixture.py`](test_coop_repair_fixture.py) — CPU unit and end-to-end fixture
  test suite.

## Run CPU Fixture Verification

```bash
python3 -I projects/algorithm_solver/literals/bits-coop-repair-v1/test_coop_repair_fixture.py
```
