# Keeping mistakes and new answers halved the size of the histories

**Inkling kept 134 of 320 owner examples. Stored history buffers fell 48.8%. It got one more later request right and two fewer across the full session.** The [frozen comparison](PLAN.md) required at least as many complete requests correct over the entire session. This selection rule missed that requirement. Keep the full history as the reference. This is open development.

[Full record](selective-full.zip) · [Two-job rehearsal](selective-practice.zip) · [Paired counts](difference.json) · [Reference implementation](../resident/RESULT.md) · [Source and checks](BUILD.md)

## What moved

One private Reploid worker on Jupiter used Inkling 2 Mini and the same 3,000-token conversation for all twenty jobs. The owner provided two decisions after each of the first 320 requests. Inkling stored 80 mistakes and the first 80 examples of an answer pair for its job. The sets overlap on 26 requests. Individual jobs kept four to twelve examples. Right answers that repeated a known pair were left out of the next prompt.

| Method | First 320, answered before feedback | Next 160 | All 480 | Later first question | Later second question |
|---|---:|---:|---:|---:|---:|
| All examples | 243 | 128 | 371 | 136 | 151 |
| Selective history | 240 | 129 | 369 | 137 | 150 |
| All examples with two learned corrections | 241 | 132 | 373 | 136 | 155 |
| Selective history with two learned corrections | 237 | 123 | 360 | 133 | 148 |

Both questions must be right on the same request. Against all examples, selective history fixed ten earlier requests and spoiled thirteen. On later requests it fixed ten and spoiled nine. Six jobs improved, three declined and eleven tied. The optional correction files used observations from every feedback turn, even when the example was dropped. With these corrections, replacing the complete history fixed six and spoiled fifteen later requests. A correction learned on the evolving history can hurt the final decisions. No corrected answer influenced which examples entered the history.

[First examples alone](../notes/SHORT.md) got 117 later requests right, [retrieval](../RETRIEVE.md) got 120 and [code](../RULES-RESULT.md) got 110. [Qwen 35B with the examples](../giant/RESULT.md) got 116 and answered faster. The [retrospective code fallback](../consult/FALLBACK.md) reached 141 after trying ten cutoffs. None of these comparisons establishes generalization to new owners or new tasks.

## Cost of one twenty-job session

| Component | All examples | Selective |
|---|---:|---:|
| History buffers after feedback | 2,983,371,580 B | 1,527,668,628 B |
| Peak history buffers | 2,991,068,936 B | 1,538,397,520 B |
| Example files on disk | 35,027 B | 17,285 B |
| Optional corrections on disk | 297,600 B | 297,600 B |
| Peak tracked device allocation | 21.24 GB | 21.24 GB |
| Peak sampled worker RSS | 3.82 GB | 2.45 GB |
| Startup including first audit | 49.39 s | 48.41 s |
| Read chat and role | 63.32 s | 63.09 s |
| Answer and learn from the first 320 | 638.16 s | 531.63 s |
| Largest extra learning time for one job | 12.45 s | 10.05 s |
| Next 160 requests | 200.26 s | 197.76 s |
| Median later request | 1.231 s | 1.213 s |
| Twenty repeats | 25.12 s | 24.86 s |
| Rebuild and check one deleted job | 20.28 s | 15.30 s |
| Restore conversation and check facts | 1.90 s | 1.91 s |
| Whole worker including checks and release | 1,009.36 s | 893.74 s |

The biggest time difference came from processing fewer demonstrations during learning. These are two full runs, one per method. They do not establish a repeatable speed ratio. Both measured the optional corrections alongside the original answers. Memory counters overlap on unified memory. The history saving concerns retained buffers. The same checkpoint and expert pool were still required. The text examples and learned observations remain private data.

Every repeated job reproduced its scores, observations and route order on the same device. Restoring the first job from its retained examples recovered its history. The original conversation, both fact probes and expert bank passed the recovery checks. The script included no new accepted turns in that chat. The [growing chat experiment](../chat/RESULT.md) is separate.

## Regime audit

The [written guides](../notes/RESULT.md) and this rule each operated across twenty jobs with sixteen feedback turns apiece. Each reduced active memory and missed a quality condition. With all examples and private corrections, 28 of 160 later requests remain wrong. Neither experiment hit a file-size constraint. Dropping information before the next question changes the model's evidence even when all prior examples were classified correctly. The optional correction did worse on the shorter evidence. Stop selecting shorter histories on these outcomes. The equal-count control was conditional on passing all three primary requirements. It did not run.

## Recount

Run from the parent directory using a fresh destination for each output. Use the [build checks](BUILD.md) for full observation verification. The public archive omits raw states.

```sh
shasum -a 256 -c -s surprise/RESULT.sha256
python3 -B rebuild_open.py open-data
python3 -B records.py open surprise/selective-full.zip selective-run
python3 -B surprise/validate.py receipts selective-run --truth open-data/truth.json --out checked.json
cmp checked.json selective-run/audit.json
python3 -B surprise/test-contrast.py resident/direct-history.zip open-data/truth.json
python3 -B surprise/contrast.py resident/direct-history.zip surprise/selective-full.zip open-data/truth.json contrast.json
cmp contrast.json surprise/difference.json
```
