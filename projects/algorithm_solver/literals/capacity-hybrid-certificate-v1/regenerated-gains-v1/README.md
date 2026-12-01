# Witnesses for the 12 additional feasible decisions

These dictionaries are regenerated witnesses. The original run's saved records retain the verifier outcome and dictionary size. The worker's word lists were discarded before writing the records. This recovery ran construction only on the ten frozen corpora named in the attribution. The original arm and wall clock results remain historical measurements.

| Corpus | Budgets verified |
| --- | --- |
| H07 | 81 |
| H18 | 73 |
| H25 | 81 |
| H32 | 80 |
| H33 | 110 |
| H36 | 75, 76, 77 |
| H40 | 72 |
| OF06 | 210 |
| OF12 | 75 |
| OF13 | 75 |

Each witness archive includes the entries, the corpus's source pin, the input paths and SHA-256 digests, and the budgets it supports. The H36 dictionary is replayed on all six input files and checked separately against the three budgets.

From a clean Gamma checkout, run:

```sh
python3 -IB projects/algorithm_solver/literals/capacity-hybrid-certificate-v1/regenerated-gains-v1/replay.py
```

The replay takes its budgets from the frozen baseline and augmented measurements. It checks every input against the frozen manifest, then checks each dictionary's eligibility and ability to spell the original input. It uses Python's standard library, the shared budget-scoring rule and the independent verifier. It performs no search. This replay establishes feasibility for the additional decisions. Proof of a lower bound and a complete recount of the full 225-question panel require separate evidence.
