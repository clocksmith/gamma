North-star link: Keep every correction for twenty jobs and use one job at a time on the same resident Inkling. Measure whether a user can switch back to any of those jobs within a second of extra delay while retaining only one active job in process memory.
Headroom check: The shared states and one reusable job slot need 285,933,568 + 205,160,448 = 491,094,016 bytes. A quarter of the reference 2,983,371,580 bytes is 745,842,895, leaving 254,748,879 bytes for scratch and token IDs. Require the same 132/160 complete later requests as the private reader, including the same 28 mistakes.

# One active job on a resident checkpoint

**Make the user's examples available when memory is scarce without asking the model to reread them on each switch.** Test a practical option for ordinary caching on the [open twenty-job stream](../TASK.md). The unit of transfer remains the small private lesson. This test moves ready states to ephemeral local storage on the same device. It makes no new claim about model quality or independent confirmation.

## What the earlier misses teach

[Retaining fewer examples](../surprise/RESULT.md) or [rewriting them as notes](../notes/RESULT.md) changed decisions. Even the strongest retrospective hybrid solved 141/160, leaving 19 cases of quality headroom. Tuning the size of a correction did little for the 20 jobs. Stop changing what the user taught. Change where the reusable state lives. A [transferred job](../delivery/RESULT.md) took a median 202.62 seconds to reconstruct on Orin. On Jupiter, the original direct worker [rebuilt one job](../resident/RESULT.md) in 20.28 s. Both times include more than file I/O. This experiment concerns a return to an already taught job, with no acceleration assumed for its first use or for a different peer.

## Operations

* Start from a fresh process, the original immutable 3,000-token conversation, the same 62-token role, single checkpoint, full [expert placement](../resident/BUILD.md), 48 visits, exact job order, labels, two readouts and guards. Use the isolated AMD research worker. Keep the existing provider up. Add a free-filesystem check for at least 16 GiB before launch. Keep all previous reserves sealed. Multiple people, arbitrary context insertion and automatic task selection are outside this test.
* Switch by loading just the selected job. Verify the digest of its entire reconstructed image against the in-process approval **before** submitting any of its bytes to the GPU. Store fresh key and value rows and the latest four short convolution histories after each confirmed answer. Keep one temporary file per job, opened exclusively in a private directory and immediately unlinked. Commit a descriptor only after the full append and data sync succeed. Closing the descriptors releases the files. There is no persistence guarantee or secure erasure claim. The separate owner lesson files remain private.
* The reusable workspace handles up to 1,024 additional job tokens on this worker. The longest actual job has 705. Keep common states intact. Reject a second in-flight job. Do not assume that pages in the OS cache are free. Report separately what file reads and writes were requested, the OS I/O counters, tracked device memory, system memory available, application RSS and the explicit buffers. Estimate neither energy nor physical SSD traffic from logical reads. Charge reconstruction, the files and all checks in time.
* Compare two rehearsal jobs, then every original request on the full hardware exercise. Check correct handling of a new job, feedback after a prediction, all reuses, read-only requests, repeats, verification, rebuilding a deleted job from the small lesson alone, restoring the chat, both facts and both bank audits. Preserve the full logit and activation hashes, expert order, history digests, feedback files, correction bytes and decisions of the direct worker. Any difference or health failure rejects that build. Keep a failure record even if fixed later.

## Decision on this implementation

The original 320 feedback turns, 160 later decisions and twenty repeats require 480 file loads in the main sequence and one extra recheck for the cold comparison. A raw estimate for the sequence is 45,841,907,712 bytes read and 3,839,557,632 written, since obsolete convolution states remain in the append log. The working file is a real cost. A ready job can instead stay in RAM where space permits. Give the same option to other methods.

1. Require all checks and the original judgments, with at most 60 s of extra adaptation per job. The input reader and its correction are unchanged.
2. At the feedback boundary require at most a quarter of the reference history buffers. Count both anchor images, prefixes, tokens, communication scratch and the full reserved job workspace. Report a conservative transient peak separately. This threshold concerns explicit history buffers only. It cannot be applied to total RAM.
3. Require a p95 load under one second including checking and restoring the requested state, without rereading any prompt. Compare the whole 160-request time and total process time with the same device's original cache. Do not call a wall-time improvement on the basis of one sequential trial. Report slower operation plainly. Stop this implementation if it fails its memory, correctness or loading gates. A simpler RAM cache remains preferable when it fits and is faster.

This is an engineering test of the cache policy, available to all competitors. It cannot establish Rung 3. The [broader comparison](../../INTENT.md) still needs fresh independent data, full chargeable budgets, strong adapter controls and independent replication.

## Reproduction

From the parent directory use a fresh destination for each build and audit. Set `DIRECT` to the full direct worker before installation. Use the exact original development queues and dependencies, the device guard and private scratch only.

```sh
shasum -a 256 -s -c working/FREEZE.sha256
python3 -B working/forecast.py resident/direct-history.zip
python3 -B working/test.py
python3 -B working/test-check.py
python3 -B working/build.py "$DIRECT" test-worker smoke
python3 -B working/build.py "$DIRECT" all-jobs cache
cmp test-worker/transfer.sha256 working/smoke.sha256
cmp all-jobs/transfer.sha256 working/cache.sha256
python3 -B working/test-interface.py test-worker all-jobs
```

The interface test uses artificial tensors and the real job schedule. Use `python3 -B working/check.py RUN AUDIT --private` on original physical output. Add `--small` for the rehearsal. Rechecking public archives omits private observations and files, so omit `--private`.
