# The compact attention edit solved 61 calls and missed 56 despite picking the right tool

The 12,360-byte rank-one correction got 61 of 128 complete calls on six open assistant domains. The same catalog with no examples got 19. Four retrieved examples got 59. The [strongest fixed combination](CONTROLS-RESULT.md) still got 67. Relative to that combination the correction fixed 20 and lost 26. Every success had already appeared in at least one of the earlier 73 methods, and adding this method to the search for a fixed pair did not raise 67. None of these comparisons use fresh evaluation queries.

[Complete results](CALLS-TABLE.md) · [Field errors](CALLS-PARTS.md) · [Protocol](CALLS.md) · [Recorded run](receipts/calls01.jsonl) · [Packet](receipts/calls01_shared.bin)

## What failed

Of the 117 right tool choices, 61 had the exact arguments. On 16 it returned too few fields and on 12 too many. Fourteen had the right count but different values, three had the right values in the wrong order, ten had the right values in order and wrong field names, and one did not parse. This partition assigns one cause of grade failure to each answer. It does not assign cause inside the network. Increasing or decreasing every answer's length would push against one side of the count problem.

## What survived

The fitting program selected step 64 with mean validation token loss 0.23264 compared with 0.31112 after 32 updates. The CPU worker served actual generated histories with no answer tokens supplied. All six loads preserved the 15 known correct factual answers with active logit RMS change 4.94156. The full model and original logits matched their digests after training and after every removal. This small factual panel does not establish general retention.

The serialized packet covers all 24 query, key and value layers. Its runtime coefficients occupy 48,416 bytes. The language catalog, checkpoint, context and code are separate. The complete six-thread run took 2,111.81 s and peaked at 31,383,712 KiB RSS. It used no sealed material. The [80-call screen](CALLS.md) failed. Retire this unchanged fitting and serving recipe. The [grammar comparison](DECISIONS.md) can test whether changing the available choices helps.

Two grading passes on Mars returned identical results. The [additional error breakdown](calls_parts.py) was designed after the score. Use python3 -B calls_report.py calls01 and python3 -B calls_parts.py calls01 for the public recount. Recomputing the latter's flags takes the private run directory, open assistant judge and tokenizer after the run name. Repeating a grade does not repeat model inference.
