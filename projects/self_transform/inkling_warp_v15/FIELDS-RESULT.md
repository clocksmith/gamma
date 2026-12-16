# A stronger external control gets 48 whole requests right

**An ordinary extractor using the frozen word states solved 48 of 128 requests, up from the previous text classifier's 36.** Four of 32 configurations reached 48, including one using only the 192 fitting examples. None reached the predeclared 116/128 headroom stop. This remains a comparison on previously studied development requests with the correct domain supplied.

[Procedure](FIELDS.md) · [Counts by method and desk](FIELDS-TABLE.md) · [Per-request outcomes without text](receipts/field.json) · [Earlier text results](DESKS-RESULT.md)

## What changed

Take the first tied setting, combining text and contextual similarity with a soft action prior. It got the operation right on 104 requests, all ordered fields right on 56, and both right on 48. Against the previous best text classifier on 256 examples it corrected 19 and broke seven. The 256-example context-only rule with no transition terms found 112 actions and also solved 48 entire requests. Only 30 of its successes overlapped the first tied setting. Reaching for the best of 32 predictions with the correct answer already in hand would cover 81. That number cannot be used as a real selector score.

A decoder limited to complete ordered field lists seen in its own desk's training examples could at best solve 85 of 128. Allowing new field orders and names borrowed from other domains raises the vocabulary limit to 125. Three test calls therefore contain a name absent from the 192 fitting examples altogether. Conversely, on the 117 requests with every required name already visible in the desk's catalog, the first tied predictor solved only 45. Most failures survive explicit naming.

## Cost and verification

Two independent Mac processes completed the fitting and scoring sweep in 3.24 and 3.33 seconds. Their full JSON files were byte-identical. The original feature extraction on Jupiter took [272.010 seconds](../inkling_warp_v12/slot_calls/OUTSIDE.md) and used 30,265,344 bytes for all captured inputs. This sweep reused that file after verifying its full digest, both allocations and every batch. There were no further model invocations. The 192-example joint predictor alone uses 853,312 dual coefficient bytes, plus training references, vocabulary (4,602 request and 9,100 local features), preprocessing and transition state. No claim that this alternative fits a tiny specialist packet. The timing excludes fresh feature extraction, and the costs of Python and temporary kernel arrays are additional.

The path solver agreed with exhaustive enumeration in 20 small checks. Recount using python3 -B field_report.py and verify FIELDS-RESULT.sha256 with its dependencies. No generated command was executed. No reserve entered the calculation.
