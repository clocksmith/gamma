# What carries the short program?

All 15 correct functions survived when only the compact edit's attention projections were installed. With only its 24 routing edits, Inkling produced zero valid native functions. Twice, the same four factor pairs applied externally reproduced **all 16 output strings** of the installed program, including the incorrect one.

These findings concern one saved program on 16 development requests. [Four examples already solve all 16](../inkling_warp_v14/README.md). The compact program and the public specialist solve the task in different ways.

| Intervention | Public specialist | Direct shared rank one |
|---|---:|---:|
| All fitted sites | 15 | 15 |
| Only Q/K/V | 0 | 15 |
| Remove Q/K/V | 15 | 0 |

The last row leaves different sets intact. The public specialist has many other sites and no router edits. The compact program retains only routers. Its attention-only run changed the text for *star*, a failure with either setting. This locates a sufficient deployed subset. It does not establish a minimal subset, eliminate a training interaction with the routers or rule out indirect changes to expert choices downstream. The estimates for a 14 MB router-only reconfiguration cannot be attached to the successful mask, which touches 283,115,520 values or 566,231,040 bytes at two bytes per value.

## CPU costs

[Recorded totals and paired outcomes](TABLES.md) cover two batches of eight in the same six-thread process. Each active unmerged run used 20,736 rank-one applications in 108 forwards. Its 15,944-byte source decoded to 57,856 bytes of FP32 factors plus 96 gains and framework state. The active factual answer count remained 15/15. Agreement of generated texts does not imply agreement of logits, skipped pairs or all future decisions.

One active run spent 0.666 seconds inside the corrections in 122.884 seconds. The repeat spent 0.671 in 121.888. Even if that work and setup vanished, holding everything else fixed, the measured saving would be 0.54% and 0.55%. The corrected path keeps FP32 factors and uses a dot and rank-one accumulation, without a weight backup. Neutral and base generated identical outputs and first-logit hashes. Neutral nevertheless took 124.379 seconds versus 113.247 for base, with most of the gap during decoding. This single ordered control pair cannot distinguish machine effects, wrapping, scheduling or other indirect costs. The two active decode pairs took 32.74 and 42.18 seconds, then 42.37 and 32.63. Neutral took 34.64 and 41.60, base 33.89 and 31.80. The slow batch moved despite identical active outputs. That makes system noise plausible. Neither wrapper overhead nor its absence is established. No CPU crossover is used to make a decision here. The arithmetic alone cannot set a 5% end-to-end bound.

## Replay

The [mask protocol](MASK.md) was frozen in dcf456238 and the [CPU protocol](CPU.md) in 4b814ae6e. In this directory run the following to reconstruct the report from hashes, scores and event logs. This checks recorded clocks without remeasuring them.

~~~sh
shasum -a 256 -c --quiet MASK.sha256 CPU.sha256 GRADE.sha256 HEMLOCK.sha256
python3 -B recount.py | cmp - TABLES.md
~~~

For live generation use the [ST14 runtime](../inkling_warp_v14/REPLAY.md), with the same sibling study directories, checkpoint, binary, data layout, worker and separate grading host. Check the source manifests before loading the model. From the ST15 directory on the worker run these commands in order with fresh directories.

~~~sh
set -e
umask 077
source ../inkling_warp_v14/cpu.sh
mkdir ../masks01 ../cpu01
nice -n 10 "$PYTHON_BIN" -Bu mask.py ../masks01 ../bundle.so > ../masks01/events.jsonl
nice -n 10 "$PYTHON_BIN" -Bu sidecar.py ../cpu01 > ../cpu01/events.jsonl
~~~

Copy the private predictions to the grading host. For each output file run the original score command, substituting the actual path for the prediction. The grader uses its original development inputs and key. The independent 64-request reserve remains sealed. The two row labels of the mask run are gates and qkv. The four labels of the timing run are external1, neutral, base and external2.

~~~sh
python3 -B ../inkling_warp_v14/score.py ../data/dev-prompts.json ../data/dev-keys.json "$prediction"
~~~

Check output hashes against the corresponding arm and grader inputs in [receipts](receipts/). New clocks are independent observations. Do not overwrite the originals.
