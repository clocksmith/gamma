# The grammar helped retrieval more than it helped the edit

**Requiring a valid call raised four-example retrieval from 59 to 68 of 128. The 12,360-byte attention edit went from 61 to 63.** None of the earlier successes were lost within each method. The strongest new control is also one call ahead of the previous [two-part ordinary combination](CONTROLS-RESULT.md), with 16 gains and 15 losses. The score required for a ten-point improvement over 68 is now at least 81.

[All 512 calls](USUAL-TABLE.md) · [First error](USUAL-FIRST.md) · [Which targets are feasible?](USUAL-PATHS.md) · [Frozen comparison](DECISIONS.md)

## Why fixing copied words alone cannot reach 90 percent

The constrained retrieval run chose 118 actions correctly, then missed the fields on 50 of those. Three require names outside the fitting dictionary. Even perfect argument completion with **these same actions** and this grammar gives 115/128, one short of 90 percent. For the attention edit the corresponding limit is 114. An improved action predictor or a broader independently supplied schema is necessary. Either one still leaves a large field problem.

The retrieval run's first disagreement on the 50 cases with a right action was an omitted field on 14, an insertion on five, a wrong name for the right value on 15, both name and value on ten and a wrong value alone on six. This classifies the first observable difference, not the underlying mechanism. The separate target check replayed all 128 reference sequences against the three presentation styles on the grader only. The maximum length was 31 including termination. The dictionary admits 125 full sequences. No increase to the 48-token limit would supply a missing name.

## Scope and costs

Each policy produced 128 syntactically legal complete responses using only its actual prior output. The correct broad domain is supplied. All six settings retained the 15 known factual successes, and the original logits and full checkpoint hashes returned. These are old open requests with repeated prior inspection. There is no blinded claim.

On the six-thread CPU worker, the measured prefill plus decoding times sum to 1,085.72 s for retrieval and 357.04 s for the edit. The scheduler shares identical input prefixes within batches. Retrieval used 18,605 distinct prefill positions and the edit used 3,636. The two approaches achieve different outcomes. Neither a throughput advantage at matched quality nor a saving due to materializing weights follows from this trial.

Recount with the three entries for this run in [verify.sh](verify.sh). Private grading used call_check.py on usual01, earliest.py on the same responses and eligibility_paths.py on the input export, open judge and tokenizer. Each check ran twice. The first-error and target-reachability analyses followed the task design. No invocation left the simulator and no reserve entered training or evaluation.
