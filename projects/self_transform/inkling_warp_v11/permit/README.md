# Which applicant's admission contradicts the inspectors?

The two-person replacement for the cumulative permission rule **passed its development screen**. Inkling was asked whether the recorded decision for a named applicant disagreed with the majority of three votes. Every report appeared twice. Only the queried name changed. Exactly one person warranted a discrepancy flag.

[Contract](PLAN.doc.jsonl) · [Reports and facts](notes.txt) · [Scores, time and tokens](TABLES.doc.jsonl) · [Independent count](count.py) · [Reproduce](REPLAY.doc.jsonl)

| Decision procedure | Right /32 | Both right /16 |
|---|---:|---:|
| Unedited, half precision at sites | 15 | 0 |
| Unedited, Q16 at sites | 15 | 0 |
| Q16 with one fitted offset | 14 | 3 |
| Eight demonstrations | 19 | 7 |
| Mark the two roles and fit ridge | 16 | 7 |
| Read the actual decision and majority, then compare | 20 | 6 |
| Read the actual decision and all three votes, then compare | 21 | 7 |

Both unedited representations ranked the right applicant higher in 9/16 pairs. A single threshold with all the validation answers available could complete only five. With exact facts a fixed additive score could order at most eight and attain that bound. The [certificate](geometry.json) pairs opposite required changes to the same coefficient. The model's nine ordered pairs fall outside this restricted score class on these records, while its decisions at the specified cutoff still failed on every pair. A simple rule on perfectly extracted facts solves every case.

## An answer can hide two mistakes

Two calls read the decision and majority correctly in 18 cases, with errors cancelling on two more. Four calls recovered the actual decision and each vote in only 10 cases. They yielded 11 further correct discrepancy decisions despite at least one incorrect input. This includes erroneous votes which left the majority unchanged. Scoring only the final answer would conceal the deterioration in faithful fact extraction.

Eight demonstrations and the four-call method each completed seven pairs. Their model work took 67.73 and 245.29 seconds respectively in the CPU reference with shared prefixes. Role-marked ridge also completed seven without a call to Inkling. No study of learned edits took place here.

The original panels and their enrollment failures remain intact. This is a single replacement policy on public development cases, with new names and domains between fitting and validation. It carries no independent confirmation and cannot be substituted into the five-group comparison after its design was fixed.
