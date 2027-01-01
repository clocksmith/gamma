# Splitting the recurrent update changed attention without improving subject selection

The same report required opposite decisions for two people. To complete a pair Inkling had to answer **both** questions correctly. Allocating two components each to the recurrent query and attention output, plus four to the final attention output, completed **1/16 pairs** on the two-subject exactly-two development cases. The unedited model also completed one. Marking the two subjects in the text and fitting a simple classifier completed eight.

[Fixed question and thresholds](PLAN.doc.jsonl) · [Results and changed cases](TABLES.doc.jsonl) · [Full decision data](records/eval.jsonl) · [Reproduction](REPLAY.doc.jsonl)

| Condition | Correct /32 | Ordered /16 | Both correct /16 |
|---|---:|---:|---:|
| Unedited | 16 | 7 | 1 |
| Both recurrent terms and final output | 12 | 7 | 1 |
| Remove recurrent query | 16 | 8 | 1 |
| Remove recurrent output | 16 | 8 | 0 |
| Remove final output | 17 | 8 | 1 |
| Role-marked text with ridge | 20 | 9 | 8 |

After 25 Adam updates only 13/24 fitting pairs were ordered, below the required 22. Training loss was 0.688 against a target below 0.35. The full intervention corrected two development answers and broke six, preserving the 15 previously correct unrelated answers. This retires this training recipe and allocation. The controls with terms removed used the remaining fitted parameters unchanged. They do not predict what retraining the smaller models would achieve.

## Why did the scores move without improving?

Across the sixteen pairs, **90.1%** of squared movement in the joint model's YES-minus-NO margins was common to both subjects. The model said YES on 22 questions instead of 30. Even a single cutoff chosen with the answers known could only complete three pairs, down from five at base. The [turnover calculation](turnover.py) measures a shared movement within each pair, which can differ from that of another pair.

A second test isolates one proposed cause. On each invocation of layer 17 we held the unedited inputs, keys, masks, biases and sink fixed, then varied only its query. In [the earlier query fit](../query17/README.md), the one-percent initial step brought **zero** additional heads to the norm cap across all three passes. Of the 1,152 head observations per pass, 480 were already capped. Only 7.6–9.1% of the proposed movement energy lay in suppressed radial directions. Yet the winning attention location changed in 46.9–58.5% of observations. By the last step, additional heads did reach the cap. This rejects newly saturated heads as a necessary explanation for the initial disruption. It does not establish why the optimizer failed.

The three projections used 172,032 bytes of unmerged FP32 factors in total. One CPU fit and evaluation took 2,556.5 seconds. This was an intervention study on known examples. It establishes neither a speed advantage nor an in-place inverse.
