# Twenty jobs transferred from AMD to NVIDIA

**Orin reproduced 158 of Jupiter's 160 corrected answers. The first answer for each job took a median 215.46 seconds.** The twenty files occupied 334,307 bytes. Reconstructing their examples on the destination dominated first use. Both the divergence and the startup cost matter for a local user.

[Plan](PLAN.md) · [Files and approval records](EXPORT.md) · [Jupiter recording](../branch/amd-history.zip) · [Orin recording](jetson-history.zip) · [Cross-device comparison](travel-full.json) · [Four changed requests](votes-full.json)

## What transferred

One private Reploid scheduler on Orin used its existing Inkling 2 Mini checkpoint. It received all twenty files created on Jupiter, a separate 6,182-byte approval table, the job definitions, the matching conversation and the subsequent requests. Each file held the owner's sixteen examples and two small learned corrections. The destination rebuilt its own conversation and every job. It received no activation history from the source, performed no fitting and saw no later labels. Only fictional open study material was used.

| Both decisions correct on a request | Jupiter | Orin | Same answer across devices |
|---|---:|---:|---:|
| Examples alone | 128/160 | 130/160 | 158/160 |
| Examples and learned corrections | 132/160 | 130/160 | 158/160 |

Those two sets of differences are disjoint. The examples alone gave better answers on Orin for two meeting requests. After correction both peers got those two wrong. The two corrected answers that changed across peers lost a correct decision each. On Orin the corrections repaired four requests and spoiled four. This is no evidence that sending the learned corrections improves on sending the examples alone.

| Request | Expected | Jupiter examples | Orin examples | Jupiter corrected | Orin corrected |
|---|---|---|---|---|---|
| j04-17 | 01 | 11 | 01 | 11 | 11 |
| j04-11 | 01 | 11 | 01 | 11 | 11 |
| j16-10 | 01 | 11 | 11 | 01 | 11 |
| j20-06 | 00 | 00 | 00 | 00 | 10 |

Each digit is one decision, with 1 for Yes. In j16-10 and j20-06 the first corrected score on Orin was just above zero, 0.007225 and 0.001064. The exact file hashes agreed. The two machines' conversation states, complete response score hashes, internal samples and routing traces differed. For the 318 decisions with the same preceding text, the median absolute change in corrected score was 0.00646. Two second questions were excluded because their first responses differed. We cannot attribute the differences to any one kernel or processor.

All twenty repetitions on Orin reproduced its own answers, full scores, observed states and routing order. The private recomputation checked 360 corrected scores to within 1.3e-14. The original conversation digest and both complete fact checks returned on that device. Both expert audits matched. All tracked history buffers were released. This is device-local recovery on a fixed conversation. It does not establish cross-device bit identity or preservation after arbitrary generated turns.

## What it cost

The original [Jupiter worker](../branch/RESULT.md) took 1,617.33 s for the full exercise, including 1,013.37 s on 320 answers with owner feedback. The transfer used a 4,877,043-byte source and data bundle with dependencies already staged. Launch-side timing for staging and verification was about 3.65 s. This is a single operational observation outside the worker transcript and includes more than the portable files.

| Orin on physical WebGPU | Cost |
|---|---:|
| Startup through the pipeline event | 132.99 s |
| Read the original 3,000 tokens | 651.01 s |
| Shared role | 13.59 s |
| Read and validate one job file, median | 1.42 ms |
| Model processing during a job rebuild, median | 200.90 s |
| Complete rebuild, median | 202.62 s |
| First answer including rebuild, median / p95 | 215.46 / 221.31 s |
| Remaining 140 answers, median / p95 | 12.52 / 13.68 s |
| Correcting one answer pair, median | 3.12 ms |
| Twenty repeats, total | 252.99 s |
| Restore and check both facts | 17.67 s |
| Entire receiving worker | 7,158.50 s |
| Peak tracked device buffers | 13,512,684,896 B |
| Peak sampled worker RSS | 16,186,867,712 B |
| Retained history buffers for all jobs | 2,983,371,580 B |

The rows overlap. Host and device allocations also overlap on this machine. This worker used the original staged expert layout. It recorded 4.83 TB of logical queue uploads. No competing method was timed head to head on Orin. The [faster AMD layout](../resident/RESULT.md) uses a larger device budget and received a separate measurement. A small transport file is useful for distribution. It does not make the destination ready instantly.

## Recount

Use the [build instructions](BUILD.md) and the full [export](EXPORT.md) to produce the original receiving input, referenced below as `$PEER`. The first comparison needs just the two archives. Rebuild the public development key for the second. The full receiver audit additionally uses the frozen packet. Private model observations stay off the public archive.

```sh
shasum -a 256 -c -s delivery/RESULT.sha256
python3 -B delivery/compare.py branch/amd-history.zip delivery/jetson-history.zip compared.json
cmp compared.json delivery/travel-full.json
python3 -B rebuild_open.py open-data
python3 -B delivery/paired_votes.py branch/amd-history.zip delivery/jetson-history.zip open-data/truth.json votes.json
cmp votes.json delivery/votes-full.json
python3 -B records.py open delivery/jetson-history.zip receiver
python3 -B delivery/check.py receiver "$PEER/inputs.json" delivery/full.sha256 branch/amd-history.zip rechecked.json --truth open-data/truth.json
cmp rechecked.json receiver/audit.json
```

This replay tests transfer on the same open requests. It cannot serve as an independent blind qualification. Self-Transform remains at Rung 2.
