# Timing amendment for matching SHA-256 work

This amendment precedes the first timed head-service turn. The [original protocol](PLAN.md), eight rounds, 5% margin, per-round vetoes, development tasks and numerical tests stand. The rank gate failed. Require the original numerical prerequisites before any timing. Neither kernel changes.

## Cost under test

Does the third-head reader M save time over the indexed reader I when both authenticate the same number of bytes? Initially I alone paid for a resident index. This could give M an advantage from the verification rule alone.

Both owners keep every original check. I hashes the actual 868-byte offsets, 130,528-byte stream and the 96-byte frame containing the scale, offset and stream digests. M takes two contiguous byte views of its existing projection, of the same respective lengths, and hashes their digests with the scale digest. No side array or matrix copy is allocated for M. The extra digest covers already checked data. Charge the work to M, never subtract it. Native I runs OpenSSL on Jupiter. M uses Python's SHA-256 interface for these extra calls. Equal lengths do not guarantee identical overhead.

### Required observations

1. Record the actual lengths and resulting checks for both readers. Two frames belong to registration, two to the first grid entry, one to each of install, undo and grid exit, and one to release. Include four native stamps and the four Python owner checks. The matched auxiliary checks add 131,492 input bytes per frame beyond the common scales. This is 262,984 bytes per ready period, 657,460 bytes per BF16 period and 1,051,936 bytes per cold period for each reader.
2. Check frame digests against a separate Python computation before timing. Count Python hash inputs during a separate smoke test. Account for the unchanged native leaf, root, scale and index hash inputs by their actual buffer sizes and the pinned C code. During timing, close each frame inside its clock, before returning to the caller. Reject inconsistent byte totals, stage counts, destinations or hashes. Record ordinary common verification work separately from the matched frames. Require identical M and I outputs and the same execution path for prefill and decode.
3. F and L attach identical two-bit LoRA factors to untouched weights. Neither issues a writer stamp. Keep their ordinary end-to-end costs including the final BF16 check. No artificial projection hashes for these references. The equal-byte hash comparison is M versus I.

These checks do not change earlier isolated timing results. Timings apply only to this workload, machine and verification policy. This test cannot promote a fresh accuracy or autonomy claim.
