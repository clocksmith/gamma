# Undo one teaching example while another job stays active

**All 20 jobs recovered the exact earlier recommendation after undo. In each check the paired job kept its own decision, scores and routing.** One local Inkling 2 Mini on Jupiter ran all 20 jobs through a private Reploid scheduler. Retaining one older revision made undo practical. Rebuilding a revoked job from approved files still took 20.26 seconds.

[Plan frozen before running](PLAN.md) · [Revision library](book.mjs) · [Practice recording](revision-practice.zip) · [Complete recording](revision-full.zip) · [Trace audit](audit.py) · [Pair checks and scores](verify_rollback.py)

## What a revision protects

The worker answered 320 interleaved requests, each followed by a confirmed or corrected label. It then answered 160 later requests without feedback. All 480 reproduced the [original recording](../resident/RESULT.md), including the model's errors, both proposals, captured activations, logit hashes and expert order. The lesson files and reader digests matched after each update. The earlier and later scores remained 243/320 and 128/160 with examples, 241/320 and 132/160 with the optional readers.

For each of ten pairs we asked both jobs about separate items. Undoing one job's last correction let us ask its last teaching question again in the precise state before feedback. It reproduced that earlier answer. Its partner received the same later question throughout. Redo restored the approved revision. We repeated this in the other direction and finally checked both jobs together. This tests isolation between two requests, with one previous revision per job. It does not establish that two skills can steer the same generation.

An attempted pair cancelled before learning. Revoking the first job denied further advice for it. Granting access again and restoring approved files reproduced that job's answer. The two original conversation probes matched after learning and at the end. The 3,000-token history and expert bank returned their original digests. Zero history buffers remained after release. These were advisory branches. The [conversation trial](../chat/RESULT.md) separately tested committed answers.

## Cost on the AMD peer

| Recorded work | Measurement |
| --- | ---: |
| Model setup and shared chat | 47.60 s and 61.48 s |
| First 320 requests including updates | 710.88 s total, 36.69 s for the slowest job |
| Feedback processing alone | 791.30 ms median |
| Next 160 requests | 199.19 s total, 1.215 s median |
| Selecting an older or newer revision | 0.007 ms undo, 0.016 ms redo, medians |
| Loading a saved history during a later request | 56.32 ms median |
| Two jobs answering two items | 2.505 s median across ten original pairs |
| Rebuild one revoked job from files | 20.26 s |
| Restore chat and check answers | 1.95 s |
| Whole worker including verification and cancellation | 1,159.24 s |

Selection only changes which state the next request will load. It takes additional time to restore the state, generate and verify the answer. Times overlap. One request overlapped a change in the live provider activity counter and was retained. No competitive timing claim follows from this run.

The 20 current lessons and readers took 332,627 bytes. Retaining current and previous took 645,157 bytes. Shared history buffers after teaching took 3,060,343,700 bytes, compared with 2,983,371,580 in the earlier [single-revision run](../ledger/RESULT.md). Peak history buffers were 3,068,040,908 bytes. Peak observed process RSS was 4,111,925,248 bytes. Tracked GPU buffers peaked at 21,235,000,656 bytes. Avoid adding these overlapping counters as if each described separate hardware.

## Recheck the recording

Use a new output directory from the version directory. The audit compares against the original GPU trace and checks the 522 scheduled attempts. The separate recount compares repeated observations within this recording and joins only public development labels. The private check additionally verified the bytes of the 60 local job files against the exported digests before packing. The archive includes the digests and omits the raw lesson files.

```sh
shasum -a 256 -c -s book/FREEZE.sha256
shasum -a 256 -c -s book/RESULT.sha256
python3 -B records.py open book/revision-practice.zip /new/practice
python3 -B book/audit.py /new/practice /new/practice.json --small
cmp /new/practice/audit.json /new/practice.json
python3 -B records.py open book/revision-full.zip /new/full
python3 -B book/audit.py /new/full /new/full.json
cmp /new/full/audit.json /new/full.json
python3 -B rebuild_open.py /new/stream
python3 -B book/verify_rollback.py /new/full /new/stream
```

This is a development check on familiar fictional jobs. An ordinary history cache can also support revisions. A new quality or efficiency claim would need [fresh blinded comparisons and independent replay](../../INTENT.md).
