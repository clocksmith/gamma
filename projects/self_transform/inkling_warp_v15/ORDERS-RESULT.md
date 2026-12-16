# One lost fact rules out the current full expert offset recipe

**Three example orders solved 15, 15 and 14 functions, but only two kept every original factual answer.** The second order lost keep-01 while active. Its post-removal factual logits and whole model were bit-exact. This is a retention failure during use, separate from restoration. The [frozen requirement](ORDERS.md) was all 15 in **every** order. Retire this full recipe as the second robust family for a selector.

[First fit](BLEND-RESULT.md) · [Two fresh fits](ORDERS-TABLE.md) · [Training and recovery](receipts/orders01.jsonl) · [Second grade](receipts/orders01_logit2.score.json) · [Third grade](receipts/orders01_logit3.score.json)

All three runs started at zero and saw the same training cases. The two additional orders each selected step 16 by validation loss. The eight-way calibration chose 1.5 for both selection and weighting in every order. Each standalone file is 3,160 bytes. The errors changed. The first missed star. The second solved star but missed wagon. The third solved both and missed cliff and cloud. Twelve of sixteen functions passed all three times. This is one familiar coding task on which four examples already solve every function.

After seeing order two lose one fact, we [predicted](HALF.md) that the earlier receiving visit would agree less well across orders and froze a test removing its offsets. The prediction and test use the same physical layers at different times. They do not change the outcome reported here. No new examples or blind data entered these runs.

Recount with python3 -B offset_report.py orders01 blend01. Verify ORDERS-RESULT.sha256 and dependencies. All function grades were computed on Mars. The worker had the development prompts only for this split. Its single resident model used six CPU threads, with 29,661,416 KiB peak process RSS and 1,425.37 seconds for both new fits, calibration, evaluation and checks.
