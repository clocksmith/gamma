# The reversible readout beat the trained low-rank controls on a second source

The earlier [development study](../phase_head/README.md) selected Triple. We carried that choice to 56 home-assistant destinations with 215 new assessment contributors. Inkling routed **707/896** requests correctly. The strongest trained LoRA within the 16,192-byte budget got **585/896**. Triple corrected 162 of its mistakes and introduced 40. Across contributors the paired comparison gave 92 wins, 106 ties and 17 losses. The adjusted one-sided probability was 3.07 × 10⁻¹³. All three budget-matched low-rank comparisons cleared the specified thresholds. The larger trained FP32 rank-56 correction got 675.

**The two harder comparisons failed.** Two native alternatives each got 709. A separate classifier got 712 within the same byte budget. The observed deficit against the strongest external choice was 0.56 points. The lower paired bootstrap percentile against the best in each resample was −2.14 points, outside the prespecified two-point margin. There is no evidence here that quarter turns were necessary. These classifiers use the same final hidden state. They do not change Inkling’s reasoning upstream.

[All methods and measurements](TABLES.doc.jsonl) · [Protocol](PLAN.doc.jsonl) · [Clock definition](TIMING.doc.jsonl) · [Per-destination counts](destinations.json) · [Receipt](verdict.json) · [Checks](CHECKS.doc.jsonl) · [Source credits and corrections](CORRECTION.doc.jsonl)

## Native execution

The selected classifier occupied 56 reserved rows. Native scoring on cached features took 1.823 microseconds at the median, versus 3.724 for E8 decoded directly from reserved space. It won all 13 single-thread timing rounds with no changed decisions. With install and verified recovery included, 896 choices took 23.90 ms for Triple and 23.14 ms for that E8 path. Keeping E8 separately resident took 3.39 ms for the choices alone. All these clocks exclude the 48-step backbone. Its assessment passes took 421.32 and 423.10 seconds.

All 100 changes across the five native methods preserved their reversible state. For Triple, the medians for reading the incoming program, checking, writing and verifying were 7.101 ms to install and 14.927 ms to recover both program and original words. The active state needs no numerical side payload. Inactive programs, shared code, temporary buffers, integrity hashes and the installation packet still cost space. Repeating the full-model pass preserved the decisions. None of the 16 unrestricted probe winners changed, including the original error.

This is evidence of an advantage over the tested low-rank updates for a fixed set of destinations. The broader native performance claim failed. No tuning or new selection is allowed on these requests.
