# A perfect copy operation would still be too late

**The retrieval prompt could solve at most 80/128 by changing only the word choices and their endings.** The corresponding limit for the shared attention edit is 78. Both are below the current [87-call minimum](LOOKUP-RESULT.md) for a ten-point lead. These are upper limits at identical model scores for every unchanged prefix. They do not cover a decoder that chooses values before their names or a new representation of the input.

[Bounds and support counts](OUTLINES-TABLE.md) · [Per-request classifications](receipts/outlines.json) · [Original predictions](USUAL-RESULT.md)

## Why the exact token prefix matters

Replay the pinned grammar to the first difference between the model's generated tokens and the required call. First remove the three cases with an impossible name. If the next correct token belongs to the action or the field name, a change only during copying cannot make the correct call. Its earlier words, delimiters and model state must still be identical. Each action, label and contiguous phrase has a canonical token sequence in the [grammar](call_language.py). A repeated phrase uses the earliest feasible position. A changed input, hidden computation or more permissive spelling would invalidate this argument.

Of the 60 retrieval misses, 35 first diverged while the grammar was naming a field and ten while choosing the operation. Only twelve first diverged while copying or deciding whether to continue. This class includes a missing or extra separator even if a subsequent name turns out wrong. Credit all twelve to get the upper bound. This is a different partition from comparing two finished calls.

## Could the reader propose words before naming them?

Fit a distribution over one to four ordered, disjoint phrases. Use the [word states](READ-RESULT.md) after six or 48 blocks, or both. For each phrase read its start, end, average and adjacent word states, with length and count biases. Normalize over complete sets by dynamic programming. Train with conditional likelihood and squared penalty 0.005. Generate the sixteen most likely sets by retaining sixteen predecessors per right boundary and count. An independent exhaustive enumeration agreed on 80 small problems including ties, covering 79,552 sets. An earlier exploratory implementation used a different reduction order and gave one fewer late first choice. The table uses only the pinned implementation.

Over four [support folds](SUBJECT.md), the first six blocks gave 149/256 correct sets at rank one and 236 within the top eight. The full model gave 140 and 223. The input here was the surviving ordinary prompt from the word-state study. No production model took an early exit. A correct set requires matching the annotated word positions, so a repeated literal at an equivalent position can be marked wrong.

Then give the role predictor **the correct operation**, a favorable diagnostic. On the eight early proposals, score each phrase against labeled support phrases using linear ridge regression, cosine neighbors or a mixture, with soft action and domain counts. Rank one for both phrases and names got at best 127/256. Even an answer-aware selection from eight proposals and eight names per field covered at most 225/256 under these rules and the supplied actions. This is a result for these particular lists. A wrong action could also change a role ranking. Do not hard-filter the grammar to these candidates. The more interesting experiment is whether a soft score before the field name can correct errors while leaving the other options available.

## Scope and reproduction

This is exploratory analysis of already exposed data. The proposal counts concern fitting requests only. Score all held-out pairs in each of the four folds without their own labels in the classifier. Reading the correct operation is limited to the role diagnostic. No reserve, new generation, model copy or actual tool action. No claim about efficiency, independence or generalization.

Run python3 -B outlines.py OPEN_DIRECTORY CAPTURE READ01 DESKS_JSON TOKENIZER USUAL01 under the single-thread environment used for READ, then python3 -B outlines_report.py to reproduce the table from the public receipt. Independent processes produced identical bytes in 5.95 and 5.88 seconds with peak resident sizes 1,049,509,888 and 1,049,296,896 bytes. These costs exclude the original model runs. Check OUTLINES-RESULT.sha256.
