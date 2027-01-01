# Reading orders

We test how one model should read a file. It can take the whole file at once,
or read in order, pause to interpret, and go back to earlier passages when
later text changes what they mean. The measure is whether the reader revises an
earlier reading when it should and leaves it alone when it should not, at the
same budget.

**Status (2026-12-10):** harness + 12 dev files ready; 5 pilot decisions proposed (pending owner confirmation); awaiting pinned model ID, spend approval & pilot freeze.

- [Study protocol](STUDY_PROTOCOL.doc.jsonl): the question, the thirteen reading
  patterns, the stages, scoring, sizing, the decision rule, and the freeze and
  isolation rules.
- [Component charter](CATSCAN.doc.jsonl): what this project owns and its invariants.

Blind test files and answer keys are kept outside this repository.

## Layout

- `harness/`: Python 3 standard-library-only package (zero third-party dependencies):
  - `passages.py`: deterministic passage splitter producing stable span IDs (`P1..Pn`) for `code`, `contracts`, `manuals`, `papers`, and `prose`.
  - `ledger.py`: structured claim and revision ledger (`claims`, `revisions`, and explicit `"considered, no change"` records).
  - `patterns.py`: implements `R0` (whole file + questions in one call), `R1` (whole file with self-check + ledger-only answer), `R7` (seeded uniform rewind replaying R8's exact rewind count, step positions, and span lengths without seeing R8's choices), and `R8` (reader-chosen rewind with allowance matched to R5: `n - 1` passages for an `n`-passage file).
  - `runner.py`: pluggable `ModelAdapter` protocol, deterministic offline `MockModelAdapter`, per-file token and search ceiling enforcement (recording stop passage and coverage on cutoff), SHA-256 freeze verification, and JSONL receipt writer.
  - `scorer.py`: deterministic blind scorer computing decision accuracy, false alarms on lookalikes, missed corrections, `reason_fails_conclusion_stands` breakdown (`dropped_conclusion`, `kept_failed_reason`), evidence credit, and paired per-file differences.
  - `dry_run_budget.py`: deterministic offline ($0) dry-run estimator computing cumulative R1/R8 token counts, analytical R6 raw-text load (0 model calls), recommended shared per-file token ceiling, and a 72-run cost table for candidate models.
  - `isolation_test.py`: executable access test verifying a sandboxed reader cannot read a canary answer key or list sibling run directories, emitting a JSON receipt.
- `dev_corpus/`: 12 self-contained development files (3 code, 3 contracts, 3 manuals, 3 papers; 16-17 passages each), `dev_questions.json`, and `dev_key.json` (40 total decisions: 24 `real_late_qualifier`, 12 `lookalike`, and 4 `reason_fails_conclusion_stands` across all four domains).
- `tests/test_harness.py`: offline unit and end-to-end tests using `MockModelAdapter`.

## Recorded pilot decisions (2026-12-10)

1. One pinned model (`gemini-4-neon-medium` via `agy`, effort `medium`, exact `model_revision` recorded in every receipt), fixed decoding settings, 3 recorded repeats per `(file, arm)` (72 runs total: 12 files x 2 arms [R1, R8] x 3 repeats). The 12-file pilot measures variance, cost, and false alarms — not a verdict on the best reading method.
2. No search (`search_ceiling = 0`). Cumulative tokens are measured in a deterministic offline dry run (`dry_run_budget.py`), one **per-run token ceiling** (`49,000` billable tokens per single `(file, arm, repeat)` run across 72 runs, NOT shared across all 6 runs of a file) is enforced alongside a strict `$20.00` cumulative `spend_cap_usd` across all billable tokens (input + output + thinking + max 1 retry/call). R6's raw-text load is measured analytically with zero model calls.
3. Ledger only at answer time for both R1 and R8.
4. Keep the existing 16-17-passage dev files for the pilot; test longer files separately.
5. Keep blind files and answer keys outside Git, inaccessible to readers and the harness author; give the scorer only the key and anonymized answers.

## Offline verification commands

Run from the repository root (zero API calls, zero external dependencies):

```bash
python3 -m unittest discover -s projects/reading_orders/tests -v
python3 projects/reading_orders/harness/isolation_test.py
python3 projects/reading_orders/harness/dry_run_budget.py
```

To write the isolation access-test receipt to a file:

```bash
python3 projects/reading_orders/harness/isolation_test.py --receipt /tmp/isolation_receipt.json
```

## Minimal programmatic usage

```python
from pathlib import Path
from projects.reading_orders.harness import (
    MockModelAdapter,
    ReadingOrderRunner,
    RewindEvent,
    RewindSchedule,
    RunBudget,
    split_passages,
)

text = Path("projects/reading_orders/dev_corpus/contract_01_cloud_sla.txt").read_text()
passages = split_passages(text, kind="contracts")
runner = ReadingOrderRunner(
    adapter=MockModelAdapter(),
    budget=RunBudget(token_ceiling=50000, search_ceiling=0),
)
rec_r8 = runner.run_pattern("R8", "contract_01_cloud_sla", passages, questions=[])
schedule = RewindSchedule.from_r8_events(
    "contract_01_cloud_sla",
    0,
    [RewindEvent(**r) for r in rec_r8["rewinds"]],
)
rec_r7 = runner.run_pattern(
    "R7", "contract_01_cloud_sla", passages, questions=[], r8_schedule=schedule, seed_r7=42
)
```
