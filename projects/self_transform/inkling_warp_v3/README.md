# IQ03 on Inkling 2 Mini reproduced 30/48 and reversed exactly

**The same GPU implementation improved exact byte-range answers from
9/48 to 30/48 and restored its quantized starting weights without a saved
matrix. Packet-only undo took 25.52 and 25.33 seconds.** Both missed the
[frozen three-second limit](GATE.doc.jsonl). Stop here. This is a development
replay on known inputs, with no new confirmation or Rung 3 claim.

| Original instruction | Q16 base | IQ03 | Archived FP16 edit | Archived LoRA | Fixes / losses vs Q16 base |
| --- | ---: | ---: | ---: | ---: | ---: |
| Strict range | 3/24 | 15/24 | 15/24 | 13/24 | 12 / 0 |
| Tensor range | 6/24 | 15/24 | 15/24 | 12/24 | 9 / 0 |

The 48 Q16 base texts matched the archived native texts. All 48 IQ03
texts matched the archived FP16 edit, including its errors. The two
samples share one contract. The historical LoRA had a different training
budget. No paired superiority claim follows.

In 19 of 21 fixes, the unedited answer already contained both correct
numbers in order. On strict item 01 the object
`{"start":20285888,"end":20580799}` became `"bytes=20285888-20580799"`.
On strict item 04 the edited answer still gave 17069615 instead of
17079615. Correct endpoint pairs rose from 28/48 to 30/48. The main gain
was serialization. All conditions passed the same eight arithmetic controls.
Both edits returned 36 followed by a newline on the separate division case,
without the [earlier trailing quote](../inkling_warp_v2/PROTECT.doc.jsonl).

## Where the time went

| Measurement | Strict | Tensor |
| --- | ---: | ---: |
| Complete packet | 444 B | 415 B |
| Recompile from archived fit, four support passes | 12.74 s | 12.62 s |
| Packet-only apply, four passes | 12.81 s | 12.70 s |
| Packet-only undo, eight passes | 25.52 s | 25.33 s |
| Of that undo, both moves including verification | 0.15 s | 0.34 s |
| Median undo with cached factors, verified | 54.59 ms | 54.00 ms |
| Median undo with cached factors, excluding hashes | 5.56 ms | 14.83 ms |

The standalone switches include verification. Each timing comes from one
complete sequence per task, with three resident on/off pairs per sequence.
More than 98% of each packet-only undo elapsed outside the two verified
moves. Even instantaneous writes and hashes would leave about 25 seconds
in support replay and factor reconstruction. The most useful systems
question is how to avoid that replay without hiding state in the decoder.

The fast path kept 344,064 bytes of factors. Both paths held a shared
28,311,552-byte integer array **in addition to** the original FP16 GPU
buffers, plus scales and scratch. The original loaded FP16 weights differ
from the rendered quantized base. Exact restoration covers both Q16
matrices, row scales and corresponding GPU views at layers 22 and 23.
One fresh-state answer per task also matched after undo. This demonstrates
no single-adapter RAM advantage or end-to-end win against cached examples.

## Evidence and limits

The data stream has 132 scored outputs and two additional reset checks.
The provider guard interrupted four attempts. The first saved all 66 strict
outputs, including the division probe. The second stopped after restoring
layer 22. The next two stopped during loading. The fifth launch completed
both full switch sequences and all remaining answers. The strict edited
weights and factors matched across independent loads. Timings above use
complete sequences only. The two output samples used identical settings.
The 48 logged support passes count completed stages only and exclude
unfinished calls. Wall time from initial open to completion, including
interruptions, was 19 min 57 s. Cloud spend was $0.

The compiler used external position choices and archived supports.
There was no model-led selection, synthesized demonstration, new task,
stacked skill, layer-17 generation, or optimizer adaptation. The
[six tests for future work](PROTOCOL.doc.jsonl) remain separate from the frozen
Self-Transform paper. The [schedule test](schedule.json) only checks the
first-pass rule. The installed session profile sets 8,192 tokens. We chose
512 for this replay and did not measure long-prompt behavior.

[Recomputed scores and paired IDs](summary.json) · [All responses and hashes](result.jsonl) ·
[Memory and operator details](IMPLEMENTATION.doc.jsonl) · [Replay instructions](REPLAY.doc.jsonl)

Run `bash verify.sh` here for offline verification.
