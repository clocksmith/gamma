# Internal adapters improved plain Inkling by up to nine complete answers

**On the twenty-job development stream, the best of six trained controls got 110 of 160 later requests right. Plain Inkling got 101, handwritten application rules got 110, retrieval got 120 and keeping the examples got 128.** These controls learned from 16 pieces of feedback per job and answered without those examples in the prompt. Their use of final-layer activations permits a host replay. Serving costs still require an implementation on the device.

[Plan](PLAN.md) · [Fitting rule](FIT.md) · [Frozen file identities](allow-plain.json) · [Development recording](trace-plain.zip) · [Recount](summary-plain.json) · [Individual choices](replay-plain-one.json)

## What changed

The shared method applies one low-rank change to the last expert output projections. The activated method applies a different change when answering each question. The two activated ranks add to the shared rank. Each file includes a 144-byte header and integrity record. Jobs share no trained coefficients. The middle tier was the main comparison in the [plan](PLAN.md).

| Method | File per job | First correct | Second correct | Both correct | Fixed / spoiled vs plain | Training votes right out of 640 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Plain | 0 B | 124 | 130 | 101 | — | — |
| Shared 2 | 13,968 B | 124 | 134 | 102 | 14 / 13 | 636 |
| Shared 8 | 55,440 B | 129 | 134 | 108 | 18 / 11 | 628 |
| Shared 32 | 221,328 B | 125 | 135 | 106 | 15 / 10 | 604 |
| Activated 1 + 1 | 13,968 B | 125 | 132 | 106 | 14 / 9 | 628 |
| Activated 4 + 4 | 55,440 B | 126 | 135 | 107 | 18 / 12 | 626 |
| Activated 16 + 16 | 221,328 B | 128 | 138 | 110 | 20 / 11 | 614 |

For the best row, eight jobs improved, five fell and seven tied. Fitting 636 of 640 feedback votes at rank two yielded only one additional later success. The count of correct feedback votes stayed the same before and after rounding on all six rows. The 160 later requests give eight observations per job. Neither the winning size nor the placement of the update transfers automatically to another problem.

### Does the first answer affect the second?

It can. On the physical GPU, changing the first token from No to Yes flipped the unadapted second answer on 9 of 160 requests. In a diagnostic using the correct first answer, the second would be correct on 128 rather than 130. The first error alone does not explain the second.

The replay scores the second question after the adapter's own first choice. Holding the original first token in history would change the second choice on one item in each of three rows. That shortcut would report 107 instead of 106 for activated 1 + 1. The other five joint totals happen to be unchanged. Both the chosen and alternative scores are preserved.

## Measurement boundary

* **Jupiter.** One private Reploid worker on AMD WebGPU recorded 480 requests and 20 exact repeats. It captured three windows of four tokens each per request, including both possible branches. Every original logit hash and choice matched its reference. The host reconstruction of the unmodified model made zero choice errors in 1,500 observations. Maximum absolute score discrepancy was 0.0000248, within the 0.005 limit. Both conversation probes, original history and resident expert digest matched after recovery.
* **Instrumentation.** The worker took 1,914.97 seconds. It spent 1,124.22 seconds recording requests with feedback, 563.81 on subsequent originals, 70.60 on repeats and 2.85 on restoration. The extra branch accounted for 258.85 seconds within those measurements. The provider activity counter moved on two requests. The worker peaked at 13.51 GB tracked GPU buffers and 9.54 GB sampled process memory. These overlap on the device. The local observation file was 304,320,000 bytes. The public archive retains the event hashes, native scores and audit. Recreating the activations requires the same model.
* **Mac.** The fitter received only the first 320 records, using the confirmed first answer for each second training observation. Extracting the 129,843,200-byte tensor and 92,748-byte index took 0.80 s by the shell clock. Six fits per job together took 8.24 s for all 20 jobs in the [first process](train-plain-one.json) and 8.17 s in the [second](train-plain-two.json), excluding interpreter startup. The slowest individual fit including write and verification took 92.60 ms. Peak process memory was 458.70 MB. Both fresh processes made the same 120 files. The combined approval list used 10,542 bytes. It was [frozen before grading](https://github.com/clocksmith/gamma/commit/7f29124fd4993503e15940c922e4909efa1e5a8f).
* **Replay.** Applying each row to the recorded states, including reload and checks, took 147–185 ms for 160 requests and 20 repeats in the first process. The [second process](replay-plain-two.json) reproduced every score and answer. These milliseconds exclude obtaining the activations. They cannot be used as the time to answer a request.

## Reproduction

From the version directory, supply the [public development key](../rebuild_open.py) as `$TRUTH` and use new output paths. The [observation worker](BUILD.md) and [fit instructions](FIT.md) cover regeneration. The [checker](recount.py) below independently checks both sets of stored host predictions against the chosen answer, both unmodified branches and the original labels. It does not reconstruct missing neural activations or serve as an independent physical replay.

```sh
shasum -a 256 -c down/ALLOW-PLAIN.sha256
python3 -B records.py open down/trace-plain.zip plain-observations
python3 -B down/check.py plain-observations receipts/queues/plain.json receipts/queues plain-events.json
python3 -B down/recount.py "$TRUTH" plain-score.json plain
cmp down/summary-plain.json plain-score.json
```
