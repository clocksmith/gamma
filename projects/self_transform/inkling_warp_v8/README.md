# CL01 — What can a better editor choose?

**Engineering evidence only.** On Inkling 2 Mini the fitted sine
program scored 27/32. A perfect selector over the four fitted
program families and the unchanged model could also score at most
27/32, even seeing each answer in advance. A rank-one adapter
scored 28/32. Only one of six original errors was fixed by any
program, and translation already fixed it.

[Table and individual decisions](TABLES.doc.jsonl) · [Reproduce](REPLAY.doc.jsonl) ·
[Methods](OPERATOR.doc.jsonl) · [Independent recount](development.json) ·
[Working manuscript](../manuscript/working.pdf)

## Why the quality trial is closed

The [protocol](PLAN.doc.jsonl) required 20–60% accuracy on each raw fitting
set. The four results were 8/8, 8/8, 4/8 and 6/8. Only weekday
deadlines qualified. The separately authored 72 questions and keys
remain sealed. All reported decisions below are from the developer's
disjoint development records. We never refitted on those answers.
The independent scorer recomputed the choices and their outcomes
from these logs. A separate implementation checked each label on
the three explicitly structured tasks, solving all 24. This is
no evidence for an advantage over a deterministic solution.

## What improved?

The two unedited baselines, FP16 and Q16, agreed on all 32 decisions.
Each CL01 specialist had the right task supplied by the experimenter.
Every edit fixed a case asking for total storage given 90 rows of
unspecified length. The four edits all missed a square image with
no side length. The dense adapter correctly recognized both missing
facts. The adapter and all four edits preserved the four unrelated
decisions when run under each of four specialists. All methods were
asked binary questions. No generation or autonomous selection claim.

Translation lost two timely replies on the weekday task. Adding a
rotation, adding sine, or adding both avoided those losses. The three
methods made identical decisions and corrected no late replies. Any
advantage over translation here is shared by the rotation control.
The [post hoc oracle](ORACLE.doc.jsonl) excludes compositions and new fits.

The [input direction audit](coverage.json) found that 44 adjacent
pairs contain 57.42% of the squared input-factor norm on the missing
information supports. That number is no estimate of achievable gain.
The [next test](next.doc.jsonl) isolates the cost of column selection by
restricting an otherwise identical adapter before testing alternative
representations on new evidence sufficiency judgments.

## What was reversible?

One resident model in d1.jsonl performed original scoring, lattice
conversion, fitting, switching and final replay. The output projection
uses one 14,155,776-byte buffer. All 32 CPU-generated packet targets
matched their GPU installations. All 200 intermediate operations along
100 scheduled transitions reached the expected digests. Both the
primary and separate fused session verified the final Q16 codes and
scales. The SHA-256 was
`54c40975603b20ce5abf9e4cfe6c5dd18c0246018c1c2d813f76f28a52edc752`.
The fused run also rechecked both logits after reset. No inverse
used any saved weight copy. The initial FP16-to-Q16 conversion is
lossy. A sequential stack test verifies state, not combined behavior.

## What did it cost?

| Measurement | Median ms | p90 ms | Worst ms | Under 20 ms |
| --- | ---: | ---: | ---: | ---: |
| Smoke reversals | 9.86 | 10.60 | 31.34 | 31/32 |
| First study, complete switches | 42.00 | 64.44 | 82.34 | 3/100 |
| Separate combined-edit run | 17.57 | 19.06 | 46.42 | 95/100 |

The strict maximum failed on both attempts. In the first study a
primitive took a median 0.87 ms in dispatch and synchronization, then
9.12 ms in readback and hashing. Each primitive also had separate host
service checks around it. The [second attempt](TRANSACTIONS.doc.jsonl) groups
all operations on a pair into a single ordered sequence, with one
preflight, one commit and one full destination hash. Its outer timer
includes the final guard but excludes the entry guard. It eliminates
per-primitive service checks within the transaction. Different processes
and guard counts preclude assigning the entire difference to the shader.
The switch target includes verification, so omitting it cannot rescue
the result. No placement or inference latency extrapolation follows.

Four selected packets occupy 2,000 bytes. Shared costs include a
9,216-byte continuous-amplitude integer row vector regenerated from
the frozen readout, 9,216 bytes of scales and 512 table bytes on disk
(1,024 on device). Row regeneration reproduced the same digest and
took 6.97 then 1.90 ms in the main run. The primary parameter buffer
and error flag need 884 and 4 bytes. The secondary kernel has a
separate 8,980-byte command buffer and flag and instantiates its own
copies of shared data. The reference sources lift.mjs, device.mjs,
lift.wgsl and matmul.wgsl total 9,373 bytes before runtime dependencies.
These are representation sizes, not peak memory measurements.
Full readbacks and CPU calibration require transient matrix storage.
The experimental prefix cache alone used 203,074,560 bytes. The
harness also retained all 32 candidate packets and eight 21,768-byte
adapter serializations. A clean serving memory win remains unmeasured.

## Fidelity checks

Full original passes and replay agreed on both logits for all 68
inputs. On the 20 selected intervention checks a fresh full pass and
a cached pass also agreed exactly. The kernel smoke compared one
2,304-output dot product against CPU with maximum error below 0.000001.
A [separate CPU differential](slopes.json) after model exit replayed
seven positions per fitting input. No binary prediction differed from
the corresponding Q16 or positive edited GPU fit. All sixteen local
slopes agreed with centered differences to within 0.0005 in absolute
loss units per full step. Four near-zero schema slopes were below
finite-difference resolution. A full positive weekday step changed
three expert sets for every family. This audit supplied no fitting
feedback. Selection used measured support losses of both polarities.
