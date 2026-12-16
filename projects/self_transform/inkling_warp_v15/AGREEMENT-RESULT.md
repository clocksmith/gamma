# Three predictions get 71 calls, with 12 unanimous mistakes

**Taking the most frequent complete call solved 71 of 128 open requests.** Against [the best single prediction](USUAL-RESULT.md), four-example retrieval at 68, this fixed seven mistakes and broke four successes. This is a retrospective three-prediction control, distinct from a single application of the compact specialist at 63. No independent data or statistical promotion.

[Recount](AGREEMENT-TABLE.md) · [Identity groups](receipts/agreement.json) · [Source record](receipts/usual01.jsonl)

## Where more computation could matter

* Retrieval and the edit returned identical text on 68 requests. On 17 of those, both were wrong. Where they disagreed, retrieval was right on 17 and the edit on 12. On the other 31 neither was right. Even choosing with the answers available gives at most 80 complete calls from these two. Taking the action from one and the entire field list from the other does not raise that ceiling.
* Add the prompt with one example per action and prefer retrieval on a three-way tie. Unanimity accepts 56 calls and only 44 are correct. Voting separately on the tool and the fields gives 70. Taking the fields from the vote and the action from retrieval also gives 71.
* Running all three policies consumed 84,637 prompt tokens and 5,348 generated tokens in the original batches. Measured prefill and generation took 1,960.39 seconds in total, excluding fitting, setup, verification, comparisons and cleanup. A server could omit the third answer on the 68 agreements when using the complete-call rule. No timing for that policy is claimed.

For a quality comparison **allowing three predictions**, ten percentage points above 71 requires at least 84. Keep the separate one-prediction comparison at 68 and its corresponding minimum of 81. Match costs before awarding a win. An application cannot treat a unanimous vote as a certificate of correct behavior.

Recompute with python3 -B agreement.py. To reconstruct the identity groups use the same script with the private usual01 directory and tokenizer as arguments. Two passes reproduced the same bytes. Votes require no answer keys. The public calculation checks each equality relation against the earlier graded success bits. The choice of voters and the decision to compare these particular votes followed inspection of the open scores.
