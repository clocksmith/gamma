# When does naming the subject help?

The first four arms are text classifiers fitted on 48 labeled cases per policy. The paired version also knows the fitting pairs. The last two give Inkling the rule in English. TARGET replaces the subject in the question and OTHER replaces its counterpart. Tags use the development name inventory. Each decision sees one case.

| Method | Disagreement | Exactly two | Permission | Amendments | All |
|---|---:|---:|---:|---:|---:|
| Plain text | 18 / 8 / 4 / 5 | 16 / 4 / 0 / 2 | 14 / 4 / 2 / 3 | 16 / 4 / 1 / 3 | 64 / 20 / 7 / 13 |
| Paired text | 18 / 7 / 4 / 5 | 16 / 4 / 0 / 3 | 14 / 4 / 2 / 3 | 16 / 4 / 0 / 3 | 64 / 19 / 6 / 14 |
| Tagged text | 27 / 13 / 13 / 13 | 20 / 9 / 8 / 9 | 21 / 10 / 9 / 9 | 13 / 6 / 6 / 6 | 81 / 38 / 36 / 37 |
| Paired tagged text | 27 / 13 / 13 / 13 | 20 / 10 / 8 / 9 | 21 / 10 / 9 / 9 | 13 / 6 / 6 / 6 | 81 / 39 / 36 / 37 |
| Unedited Q16 | 17 / 9 / 1 / 8 | 16 / 7 / 1 / 5 | 22 / 14 / 6 / 13 | 16 / 6 / 0 / 6 | 71 / 36 / 8 / 32 |
| Tagged Q16 | 17 / 8 / 1 / 7 | 16 / 7 / 1 / 6 | 22 / 15 / 6 / 14 | 16 / 6 / 0 / 6 | 71 / 36 / 8 / 33 |

Each cell reports correct items, ordered pairs, complete pairs and the best increasing threshold ceiling. Per-policy denominators are 32, 16, 16 and 16. The final ceiling sums four separate hindsight cutoffs.

The rewrite reached four additional complete pairs on 0 of four policies. The separate two-policy test failed.

## Item changes against raw Q16

* S1 corrected S1-val-8-1
* S1 lost S1-val-1-0
* S2 corrected none
* S2 lost none
* S3 corrected S3-val-2-0, S3-val-7-0
* S3 lost S3-val-0-1, S3-val-8-0
* S4 corrected none
* S4 lost none

## CPU path on the 128 validation inputs

The marked prompts took 13,558 tokens and 4,141 packed nodes. The direct prompts took 13,558 tokens and 2,854 packed nodes.
Normalization took 1.07 ms, encoding 31.82 ms, building prefix links 504.34 ms and model evaluation 195.18 s. The earlier direct arm took 129.24 s for prefix links and evaluation. These sequential measurements omit setup and the grouping search. Sharing prefixes across the two reports changes the cost. No live serving advantage follows.
