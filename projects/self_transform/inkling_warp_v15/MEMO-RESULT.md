# Avoiding an expert call can save no transfer at all

**The best bounded repeated-token rule removed 8.89% and 8.75% of simulated traffic.** Both fell short of the [ten percent floor](MEMO.md). Keep the ordinary six-expert decode control, which saved 15.09% and 15.04% before any accuracy test, and stop the proposed reuse of old vectors.

[Recount](MEMO-TABLE.md) · [Per-request counters](receipts/device01.memo.json) · [Underlying GPU run](DEVICE-RESULT.md)

The distinction matters for the next design. On the fresh specialist, searching the last 16 positions found 6,187 matching experts and saved 8.20%. Keeping just the most recent use of each expert found 2,828 matches and saved 8.89%. An expert's weights may already be resident. Removing a call also changes which addresses survive for later positions. An avoided computation and an avoided transfer have different values.

The unbounded lookup saved 18.93% and 18.85%. Always using an old value whenever one existed removed almost every expert evaluation during generation. Neither was eligible. Both assume that subsequent choices remain identical, even though a different hidden state can make an earlier output wrong. We made no approximation to a live model, measured no elapsed benefit and infer no accuracy result. The reference comparison includes the full cost of request prefill in bytes. The example arm has a larger share of prefill and saved only 3.04% under the best bounded rule.

Two executions took 2.42 and 2.46 seconds on Mars and produced the same 20,993 bytes. The exact arm reconstructed every [profiled transfer total](PROFILE-TABLE.md) on the 24 cases. Use MEMO-RESULT.sha256 and the command in verify.sh.
