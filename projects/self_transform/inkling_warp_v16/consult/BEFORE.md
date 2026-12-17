# Choice using only earlier votes

The [frozen selector](PLAN.md) picked the full history on nine jobs, retrieval on six and no examples on five. Its one-size alternative chose the full history. The more constrained version with five available histories picked five, ten and five. These are decisions about what to try, without a claim of accuracy.

[The choices](assigned.json) were computed after the 320th feedback item on the last device queue. Its first 320 predictions, through the checkpoint line inclusive, have SHA-256 `43a265b87a5bb6c22afbb8f3415923fb162e983d5e4a5b160bdb3f63bc6295ff`. No later record from that queue was read. The base and cached results were already public. The CPU selector took 41.84 ms here, in addition to collecting the three traces. The [original precautions](PLAN.md) still apply.

The [retrieval programs](../portable/feedback/retrieve.json) similarly use only the first 320 two-question observations. Two local processes reproduced all 180 files and 20 full-precision vectors. These hashes are for this fit, not a test score or a timing claim for installation on the device.
