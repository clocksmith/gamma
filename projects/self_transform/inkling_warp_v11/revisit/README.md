# Longer training changed 44 decisions and left accuracy unchanged

On the 64 public decision-list cases, continuing the original three-site rank-four LoRA fit from three to 25 steps left **33 correct**. On exactly the same items, 22 errors became correct and 22 correct answers became wrong. Both models put 19 of 32 pairs in the correct order. Complete pairs rose from two to five. The original two complete pairs on the combined policy both disappeared.

[All measurements and changed IDs](TABLES.doc.jsonl) · [Frozen design](PLAN.doc.jsonl) · [Independent verdict](verdict.json) · [Reproduction](REPLAY.doc.jsonl) · [Loss decomposition](../attribution/)

## What the test isolates

All three original three-step adapters reproduced bit for bit on Jupiter. We tried continued training, the larger decaying learning rate with regularization, a negative-gradient SVD start, and their combination. This cost 300 updates across twelve fits. Each task has four opposite-answer training pairs. Every endpoint was fixed before scoring the historical validation cases. No blind cases were opened.

Ordinary continuation ordered all four training pairs on each task. On Intake the loss fell to 0.34897 with seven of eight training answers correct. On Appeal it still predicted only four correctly and completed zero pairs. The profile of scores matters. A positive item can beat its paired negative while both remain on the same side of zero. And the best cutoff need not work for every pair.

The gradient start was locally downhill at all nine sites. At one percent relative displacement per site it raised initial loss on all three tasks. On Intake it raised the loss from 1.271 to 12.768. A descent derivative does not validate a finite change to three matrices. None of the four settings met the joint training criterion or the transfer criterion. Only one of the twelve individual fits met the specified training threshold.

On validation, the four 25-step settings scored 33, 34, 32 and 32 correct respectively. Four demonstrations gave 35 and ordinary execution of the published decision lists got all 64. This retires these recipes for these tables. The result gives no general bound on what a trained adapter can learn. The separate five-group comparison uses narrative inputs and six times as many training examples per task.
