# Carry a project decision to another machine

**The NVIDIA peer gave the same paired advice as the AMD source on both practice requests. Neither request reproduced the source model’s internal scores or routing.** Both requests started with the same raw choice `10` and both moved to `11`. A constant answer would also match these two examples. This rehearsal tests the transfer and removal code. It cannot tell us whether an unfamiliar project gets better advice.

[Plan](PLAN.md) · [Source](../practice/practice-plain.zip) · [Receiving run](cross-toy.zip) · [Paired comparison](travel-toy.json) · [Startup](startup-toy.txt) · [Learning times](timing-toy.json)

## What traveled

Four files, each 14,133 bytes, encoded two projects each for book repair and photo curation. Each project learned from two examples on the source side. The [receiver input](toy.json) holds the new requests, the shared conversation, public questions, permitted choices and the approved identities of those files. The peer used its own copy of Inkling. It saw neither the old feedback examples nor the other machine's cached tensors. The transfer manifest covers the executable and input separately from the 56,532 lesson bytes. Network transit time was outside the worker timer.

Reopening the files with a second implementation on the original AMD observations matched the learner on both items. The [source record](host-toy.json) includes 28 rejected attempts covering invalid approvals, withdrawn files, corrupt bytes and invalid numbers. On the NVIDIA device, disabling each project in turn made four further requests. Each opened only the remaining file and recovered its decision and corrected score bits. Each also matched the original NVIDIA model logits, routes and recorded internal observations for that request. Both earlier chat answers, the 3,000-token root signature and the 15,670,444,032-byte expert store passed the local recovery checks.

The maximum absolute change in any of the four corrected scores **between devices** was 0.038422. Both raw choices agreed, although both logit hashes changed. This is why removal gets a same-device comparison and portability gets a separate test.

## Time and memory

| Operation | Observed |
| --- | ---: |
| Source CPU fit and file updates for this method, after extracting the source observations | 3.987 ms |
| Source CPU preparation shared by the compared methods | 36.602 ms |
| Source CPU readback of both paired answers and four survivor checks, combined | 0.840 ms |
| NVIDIA clean-page staging before launch | 14.43 s |
| NVIDIA worker startup through pipeline preparation, including first expert digest | 144.72 s |
| Register the four file permissions | 1.44 ms |
| Read the shared conversation | 488.26 s |
| Read the common role | 9.43 s |
| Two new requests including both file decisions each | 21.14 s |
| Portion of those two requests spent reopening files and computing the decisions | 59.17 ms |
| Four survivor requests | 42.17 s |
| Closing expert digest alone | 12.73 s |
| Whole NVIDIA worker, including probes, audits and cleanup | 745.36 s |

The source run, with instrumentation and repeats included, took [132.25 seconds](../practice/RESULT.md). The table has nested rows. The wall clock from first staging sample through the final recorded event was 761.0 seconds. The receiver reported a peak 21.24 GB of tracked device buffers including 290.24 MB for two snapshots and scratch. Host and device memory overlap on this system. The six observation records occupy another 331,776 bytes locally. These timings belong to the rehearsal. They give no competitive speed estimate.

## Offline check

Run from the version directory with Python 3.11 or later. The [build notes](BUILD.md) cover separate private checks against the model files and raw observations. The commands below verify the open event records, including the observed responses after removing the files. They cannot independently regenerate the private observations.

```sh
shasum -a 256 -sc bridge/PRACTICE.sha256
d=$(mktemp -d)
python3 -B ../inkling_warp_v16/records.py open bridge/cross-toy.zip "$d/run"
python3 -B bridge/check.py "$d/run" bridge/toy.json bridge/toy.sha256 "$d/check.json"
cmp "$d/check.json" "$d/run/audit.json"
python3 -B bridge/compare.py practice/practice-plain.zip bridge/cross-toy.zip bridge/host-toy.json "$d/pair.json"
cmp "$d/pair.json" bridge/travel-toy.json
```
