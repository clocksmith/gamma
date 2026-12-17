North-star link: Can one resident Inkling retain what it learned from 320 confirmations and corrections across 20 jobs with less memory, let the owner remove any one job, and recover it from a small private history?
Headroom check: Separate snapshots retain 6,416,138,240 bytes. On these exact lengths one root plus updated rows and histories predicts 2,975,334,400 bytes, a 53.63% reduction. That leaves 232,734,720 bytes for extra buffers below half the old total. Require the original 128/160 complete calls and every original decision, including errors. Improving quality is a separate question.

# Share the conversation across jobs

**The original cached assistant already benefited from user corrections. This experiment tests the cost of preserving that behavior.** Use the same [development stream](../PLAN.md), [physical cache receipt](../CACHE.md), byte-exact inputs and previously measured correction reader. Ordinary copy-on-write caching is an implementation baseline. This is neither an independent qualification nor evidence for a special weight operator. No sealed data or external actions.

## What is stored

Each job adds only its header and ordered examples, with both actual user decisions. One private file records those token IDs, the model, role and task fingerprints, and a checksum. The digest must be on the caller's trusted list. No shared chat or model bytes go into that file. Anyone who can read the file can recover the original examples. Keep it local. Budget independently for the installed history, the transient upload and the optional learned correction. This is an experiment with explicitly named jobs.

The [cache](pages.mjs) keeps one immutable root with checked descendants. Each append inherits the undisturbed key and value rows of 48 visits, splitting the wrapped sections of 40 rings where necessary. The other eight caches grow. Record all four short convolution histories anew. At 196,608 bytes of keys and values per extra token and 3,833,856 bytes of auxiliary state per history the forecast is

    269,910,016 + 62 * 196,608 + 3,833,856
        + 13,289 * 196,608 + 20 * 3,833,856 = 2,975,334,400.

The job suffixes run from 615 to 705 tokens after a 62-token shared instruction. Count whole allocations, even for blocks used in part. Count the upload buffer and typed token IDs separately. Report the real peak process RSS and tracked device watermark. Metadata, provider staging and JS objects can make the practical win smaller. Restore every used byte into one active device history. Measure that time. No claim of zero copying.

## Procedure fixed before this run

1. Build with [package.py](package.py) from the original cache directory. The worker and input pins are in the two manifests. Run CPU layout, isolation and lesson checks. On six open practice requests and two repeats, require the conversation digest, facts and repeat agreement, successful cold reimport and unchanged resident expert digest before scaling up. Use a private worker only. A second device may run this small mechanics check. Check each device against its own starting state. No timing comparison between architectures.
2. Run the complete cache order once on the same AMD host. No new prompts. Require bit-identical original tokens, constrained scores, complete logit hashes, sampled state hashes, route signatures, confirmed history digests and repeats. Preserve the 3,000-token root and the two original answers across learning and at release. Any mismatch voids the memory comparison. Count every failure and retain its source. The small readout runs on the stream as a separate comparison to its [offline replay](../CACHE-TABLES.md). It may change the displayed vote. It cannot change what gets stored as feedback.
3. After the repeat check drop the lexicographically first warm job. Rebuild it from its local file while the remaining jobs stay loaded. Charge disk read, checked role restore, reprocessing example tokens, capture and device verification. Require its original history digest and ticket. Charge cold import separately from warm use. Validate all 20 file contents and both decisions per example. Ask no further questions on those cases. This tests one physical recovery, not arbitrary context transfer.
4. The implementation target is at most half the original retained snapshot bytes including typed token IDs and host reconstruction scratch at the feedback boundary, a lower peak retained buffer count in bytes and no regression in any original answer. Report time and memory even if slower, including the service guard, audits, checks and private job reimport. Report role import and storage, training and request costs separately. Do not claim the whole model uses half as much memory.
5. The stronger alternative remains a combination of ordinary examples with code. A score-gap fallback reached 141/160 in an exploratory sweep on these same answers. It is ineligible for confirmation here. A smaller history cannot erase that quality gap. Compare against retrieval and the larger general model independently. Every existing reserve stays sealed.

## Rebuild

Use a separately regenerated cache directory using the [original builder](../build.py). Set `CACHE` to its path and use new destination paths. No network or credentials are needed for the CPU checks.

```sh
node test-pages.mjs
node test-lesson.mjs "$CACHE/inputs.json"
python3 -B package.py "$CACHE" new-practice smoke
python3 -B package.py "$CACHE" new-queue cache
cmp new-practice/transfer.sha256 smoke.sha256
cmp new-queue/transfer.sha256 cache.sha256
```
