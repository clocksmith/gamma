# Sixteen feedback turns helped seven jobs and hurt four

**Inkling got both decisions right on 101 of 160 new requests. The primary correction method reached 104, the best size reached 105 and [ordinary rules](RULES-RESULT.md) reached 110.** A small reversible output file kept 159 of 160 answers from a learned teacher in host replay. A same-size ordinary adapter kept all 160. This is an open development result at Rung 2.

[Every job, learning curve, timing and file size](PLAIN-TABLES.md) | [Plan](PLAN.md) | [Inputs](receipts/queues/plain.json) | [Record](receipts/queues/plain.zip) | [Hashes](PLAIN.sha256) | [Regime audit](REGIME.md)

## One model, twenty jobs

A private Reploid worker on an AMD peer ran Inkling 2 Mini on Doppler WebGPU. It kept one 3,000-token conversation. A different job arrived every turn. Of the first 320 decisions, 97 needed a correction and 223 were confirmations. The user feedback here came from an independently written fictional [exercise](AUTHORING.md). Each method committed two answers before receiving the correction. None received labels on the last eight requests per job.

The primary 61,984-byte reader per job corrected 12 pairs and broke nine. Seven jobs improved, nine tied and four declined. Photo archive review went from four to six successes in eight attempts. Book selection went from four to two. During the first 320 requests the reader got 220 pairs right, three fewer than the original. Scores from different rounds are on different requests. They do not establish that later rounds got easier through learning.

The 14,880-byte reader gained 13 and lost nine. The 254,496-byte version reached the same count as the primary. Use the [size sweep](PLAN.md) to understand the tradeoff. Picking the best size from the final scores would consume these cases for selection.

## What ran live

The two decisions are independent readouts of one forward trajectory. The second question always sees the original first choice. Changing the advice cannot change the following input. We verified file removal during scoring and repeated 20 requests with matching state and score hashes. Both earlier chat probes matched at the feedback boundary and at the end. The calibrated expert bank matched its original digest. These checks cover a temporary consultation. They leave long-term behavior, free generation and correction of a committed conversation untested.

* All 500 attempts including 20 repeats settled. The complete run took 1,535.48 seconds. The first 16 answers and updates took a median 43.44 seconds per job and at most 51.22. This sums time spent on that job during interleaving. The first answer did not wait for all 16 labels.
* The primary method needed at most 43.20 milliseconds per job for recorded updates and readout calls over the feedback period. Median binding was 0.188 ms. Each scored answer including shared work took a median 2.753 s. All methods shared the forward pass, observers and checks. Per-method end-to-end savings cannot be inferred.
* The primary catalog used 1,239,680 bytes for 40 files. The worker also used a 541,851,648-byte shared snapshot and recorded a peak of 13,512,684,896 bytes of tracked device allocation. Host, device and file counts can overlap. The 55,296,000-byte observation log is a research cost.
* A separate Python implementation regenerated every one of the 200 live files byte for byte and reproduced all 4,800 scores within 1.46e-14. This is numerical replication on the same observations. Independent physical replay remains open.

## Can a larger correction be compressed and undone?

We used only the first 320 observations to fit [two output decisions per job](portable/PLAN.md). The [solver change](portable/SOLVER.md) preserved the objective. The dense teacher fixed 14 and spoiled 11 original pairs. Native BF16 and unrounded decisions agreed on all 160. The teacher itself trailed the application code by six.

* At four bits the fitted reversible program used 2,612 bytes per job, 52,240 total versus 120,064 with the best tested lossless dense encoding per job. Nineteen jobs met the half-size criterion. It lost one correct pair in language study cards and gained none. Eight bits did not recover it. The unrefined four-bit version tied the teacher's score through three gains and three losses.
* Rounding the same update to an ordinary four-bit rank-one output adapter reproduced all 160 pairs at the same size. This is a strong reason to use the simpler implementation for this particular conversion. It is a restricted two-choice endpoint. Internal adapters can use other sites.
* On an ARM Mac the host fit and conversions across all 20 jobs took 2.609 s after collection. Median fetch, checks, decision, install and recovery for the fitted reversible file took 0.555 ms versus 0.189 ms for the ordinary nearest one. These times omit GPU inference. The decision replay used the checkpoint's actual output rows and captured states. The 960 original choices agreed with Doppler with maximum score error 0.000024. No native weight change was served on GPU.
* All 360 forced cancellations and 720 repeated field operations passed on the host. A separate Node implementation checked all 180 files and reversed 400 changes to the exact initial row. This checks the edited row and its inverse. It does not establish whole-checkpoint recovery.

## Reproduction

From this directory run the following with assertions enabled. Use the same Python environment as [the solver](portable/SOLVER.md). The archive includes the trained compressed programs, chronological events, paired predictions and stage costs. Original checkpoint rows, raw hidden states and private machine paths are excluded. The final command can also take `--rows /path/to/terminal.raw` from [the local extractor](portable/extract.mjs) for an independent Node install and undo. Recreating the raw observations requires the pinned model and worker.

```sh
shasum -a 256 -c PLAIN.sha256
python3 -B check_stream.py plain
python3 -B tables.py plain | diff -u PLAIN-TABLES.md -
```

The cached, retrieval and [larger peer](giant/PLAN.md) controls are separate arms. The [balance limitation](BALANCE.md) applies to every method. No reserve or private customer data was used. No deployment follows from this exercise.
