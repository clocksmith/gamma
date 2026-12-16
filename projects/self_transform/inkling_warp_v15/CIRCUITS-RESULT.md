# Stop before training the selector

**Only one family met the reliability rule.** The first three attention fits solved 16, 16 and 14 functions while keeping 15 facts every time. The same 14 functions passed in all orders. The smaller interventions each failed at least one requirement.

[Complete ledger](CIRCUITS-TABLE.md) · [Rule set before the two new runs](CIRCUITS.md) · [Attention](BREADTH-RESULT.md) · [Feedback](EXCHANGE-RESULT.md) · [Output](CARRY-RESULT.md)

| Candidate selected by validation | Program bytes | Native functions | Facts retained | Decision |
|---|---:|---:|---:|---|
| Attention | 12,360 | 16, 16, 14 | 15, 15, 15 | Qualifies |
| Feedback offset | 2,728 | 16 | 12 | Stop on retention |
| Output offset | 1,576 | 0 | 15 | Stop on generation |

Three qualifications matter. First, scaling each message in place of shifting it did yield 14 functions and 15 facts once. The validation rule selected the shift. Second, the smaller files took roughly 315 seconds of optimization and validation against roughly 357 seconds for attention. The size ratio does not carry over to construction cost. Third, one successful candidate would leave a supposed circuit selector no real selection to make.

The screens cost 6,689.01 seconds including unsuccessful trials and repeated model setup. This total counts [the earlier breadth study](BREADTH-RESULT.md) once. It excludes separate preparation and Mars grading. The [six open assistant domains](CATALOG-RESULT.md) have room for better execution, but these results give no two-tier comparison there. No selector or autonomous development claim follows. No unseen evaluation took place.

Verify CIRCUITS-RESULT.sha256 and run python3 -B circuit_report.py - - for the table. The dashes represent two mandatory stops. The [public check](verify.sh) reconstructs both families' full reports before combining the evidence.
