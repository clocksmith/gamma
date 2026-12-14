# Can the two-byte construction switch quickly?

The [reference](../narrow_merge/README.md) answered the arithmetic question. All 100 changes succeeded but the median was 899.599 ms on a single Apple core including preflight and two full hashes. The purpose here is to try the same **unchanged** 15 accepted states on a six-thread Jupiter CPU. The six-rank generation study has priority. No numerical work on that CPU until its current study is complete. No physical GPU.

## Hypothesis

Most BF16 inputs here are far enough from zero that an FP16 rounding cell is much smaller than the local source spacing. Compute those lanes directly. Restrict exact searches to places where collisions or a donor ambiguity are possible. Do not refit any factor or change a single destination bit. A different rounding convention would be a different test.

First check the code on synthetic rows, compare every registered image and inverse against the frozen [flat digests](../narrow_merge/direct.json), and check every move against newly calculated position-sensitive parallel SHA-256 roots. The live process starts with one BF16 array. Compute reference roots from scalar rendering, or from an independently produced, hash-matched rendering of the frozen reference states. Keep only cryptographic digests and factor data between switches. Never keep a per-state correction list. Reject nonmembers before mutation. Require exclusive ownership, immutable factors, unchanged rounding and a clean process. A failed digest is fatal.

Registering the 16 allowed states permits a different contract from the arbitrary unchecked-input scalar test. A registered move starts at a verified state under exclusive ownership. Decoding it and encoding another registered state has already been checked on this exact root. Each new program still requires full preflight before registration. Price registration in full and disclose whether it needs a temporary copy. Check that each permitted ordered pair of old and new masks uses just the independently registered inverse and forward functions without assumptions about the specific edge. Measure one extra audit with the full source hash on every transition under the same conditions.

## Measurement and falsifier

Replay [the prior schedule](../narrow_merge/schedule.json) unaltered on real CPU hardware. Include the first request and all final returns. Publish the total latency from entering the caller through adapter identification, reconstruction, editing and verification, with median, p99 and maximum. The primary regime requires **100/100 under 20 ms**, no inequality of any destination hash, exact final BF16 flat SHA-256 values and no saved weight buffer. Report the two-sided audit independently. Measure startup preparation, RSS, adapter bytes, the shared decoder and per-thread workspace separately. Use 6 CPU threads and leave remaining capacity alone.

Also compare the conventional sum plus a packed inverse index with the same factors and arithmetic, with its real recovery bytes charged and a hash that covers the stream as well as weights. That arm may have a better cost or fidelity. A numerical speed result for these sites cannot by itself imply better predictions, a faster full model, or success on a four-skill workload. Failure leaves those claims open and identifies the time split for the next design. The 192 reserved requests stay closed.
