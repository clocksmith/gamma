# A 3,440-byte specialist, with a counterexample to combining shortcuts

**Exporting just the learned values preserved 15/16 correct functions and 15/15 factual answers. Transferring the best full attention schedule to the smaller program dropped it to 9/16.** All seven failures were syntax failures. This is a case where choosing a location and choosing a schedule independently gives the wrong answer.

| Target of the rank-one correction | Original visits | First and third at √1.5 | Difference |
|---|---:|---:|---:|
| Query, key and value | 15 | 16 | +1 |
| Value alone | 15 | 9 | −6 |

The smaller program kept `star` but lost `signal` at the original strength compared with full attention. The transferred schedule also lost `amber`, `boulder`, `cliff`, `field`, `park` and `yacht`. Both programs kept the 15 originally correct facts in both schedules. The seven-function interaction describes the four cells on these requests. It does not identify a particular query or key as the cause, and it is not a held-out effect estimate.

## What shrank?

The [standalone file](value.bin) is 12,504 bytes smaller than the 15,944-byte source, a 78.4% reduction in the **learned packet**. That comparison includes the source's unused router parameters and site metadata. It is a post-training extraction from the original joint fit, with no saving demonstrated for training. Recurrent timing is selected by the caller and costs one additional byte if included in a packet. The base checkpoint, fixed implementation, deployment manifest and request histories are separate. The two unpacked FP32 vectors occupy 13,312 bytes plus gains and interpreter overhead. This is a standard external additive operation. Any identical implementation has the same opportunity.

The source file was needed for export. The worker applied the smaller file directly. Unpacking it reproduced the original [value mask](BREADTH-A-RESULT.md) exactly in a fresh process. The generated tokens, output text, two batches of first-token logits and full active factual logits all matched by digest. Both schedules recovered the original model and logits. There is no claim about timing from the single decode clocks.

[Plan and layout](VALUE.md) · [Replayed results](VALUE-TABLE.md) · [Events](receipts/value01.jsonl) · [Full attention controls](AMPLITUDE-RESULT.md)

Check VALUE-RESULT.sha256 and run `python3 -B value_report.py value01`. This recount verifies the export from the original, the reference mask and both grades. The [exporter](value_code.py) can also recreate the file directly. Four examples still solve every request on this development task. No reserve was used.
