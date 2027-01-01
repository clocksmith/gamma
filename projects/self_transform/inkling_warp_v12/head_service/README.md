# Full costs of serving the same eight functions

**No 5% saving.** In [eight balanced rounds](TABLES.doc.jsonl), an embedded recovery program reached the required saving once against the index, once against fused LoRA and never against library LoRA. The [rule](PLAN.doc.jsonl) required eight rounds against each alternative, both with a prepared program and when starting and ending in BF16. Both windows gave the same counts. The measured total ready time was 1.01% above the index, 1.01% above fused LoRA and 2.62% above library LoRA. Shared CPU work and timing variation preclude ranking small differences here.

**What the user gets.** One resident Inkling generated the same 281 tokens on every turn. All eight previously seen functions passed 324 inputs each. Every method kept the 15 originally correct factual answers under binary and unrestricted decoding. The model returned to its original 822-tensor digest and exact baseline scores. The [first auditor rejected its reference](CORRECTION.doc.jsonl). These numbers use the separately pinned [corrected recount](recount.json), which requires exactly the same initial and final scores as the earlier two-byte reader. This was a correction after the run. The 192 unused operation requests remain sealed.

| Method | Ready median, seconds | Total ready, seconds | Rounds with 5% saving for embedded |
| --- | ---: | ---: | ---: |
| Embedded | 43.391 | 355.722 | — |
| Index | 43.198 | 352.169 | 1/8 |
| Fused two-bit LoRA | 43.261 | 352.160 | 1/8 |
| Library two-bit LoRA | 43.315 | 346.642 | 0/8 |

Each batch used one externally selected program. The embedded method took a median 6.52 ms to install and 6.20 ms to reverse after registration and grid entry. The [100-change test](../phase_service/TABLES.doc.jsonl) used low-bit recovery in a separate session. This comparison used the third heads. Neither setup demonstrates autonomous selection.

## What the clocks cover

The three projections share one 42,467,328-byte buffer. Both integer methods register three 4,092-byte programs, 3,456 bytes of coefficients, 6,912 bytes of row exponents, a 4,096-byte sine table, 10,784 bytes of state and verification records, and per-thread scratch of 200,708 bytes for registration or 4,276 for serving. The index adds 130,528 bytes plus 868 bytes of offsets. The embedded method uses spare bits of the third attention heads and masks them during reading. The two LoRA readers expand the same 4,092-byte program into 64,512 bytes of factors. None needed a backup of the matrices. See [per-turn workspace](recount.json). This ledger excludes the model's remaining tensors, executable code and allocator overhead.

The [hash amendment](AMENDMENT.doc.jsonl) equalized timed SHA-256 input lengths for embedded and indexed methods. Including generation, each processed 91,632,175 bytes per prepared batch, 176,995,867 including grid entry and exit, and 517,213,987 including registration and release. Equal lengths do not imply equal hashing overhead. One supplement ran through Python and the other through native code. The unmerged LoRAs incurred their actual checks. Jupiter used six CPU threads on a shared AMD Ryzen AI Max+ 395.

In the [secondary calculation](SCOPE.doc.jsonl), the three measured projection bodies and all work outside generation together occupied less than 0.74% in the two decision windows and less than 1.15% including cold setup. Removing even this much time assumes the rest of generation stays unchanged. Improving only the switch cannot reach the 5% goal under that assumption. This gives no limit on another implementation, a different workload or effects outside these intervals.

## Reproduce

Run `bash reproduce.sh` here. It verifies the frozen files, reproduces the original rejection, checks the corrected reader against an earlier signed-off result, recounts the decisions and reconstructs both tables. The [timestamps and digests](head-events.jsonl) cover every turn, the four separate factual checks and final return. [The digests](https://github.com/clocksmith/gamma/commit/c7515c1dfb5075e17d3b09e7923ae9d8955b969b) preceded private interpretation. [The reader correction](https://github.com/clocksmith/gamma/commit/396d40a82dba4f3605ed6f1491ab1a7897a3374c) preceded the corrected timing recount.

The [worker](launch.sh) requires the private model, prior numerical builds and [admission receipts](admission.json) in its original layout. To repeat interpretation, run `grade_bursts.py` with the private generation directory and pinned tokenizer in that environment. The [public grades](head-session/grades.json) allow recounting without releasing raw token sequences. The [scope calculation](ACCOUNTING.doc.jsonl) was specified after the first fixed-order measurement. It did not change the decision rule.
