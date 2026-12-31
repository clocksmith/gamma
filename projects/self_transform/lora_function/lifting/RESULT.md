# A sine of Inkling's stored weights can be written into them and taken out exactly, but nothing yet gives it a skill

**The format works. A sine edit changed 78.1% of the weights in Inkling's 120 attention matrices, inside the stored BF16, and came out with no wrong bit.** Every other weight in a row moves by a sine that depends on the ones between, and then the reverse, so this is a real function of the stored weights. Its numbers are made up, no model ran, and it carries no skill.

One program wrote each edit in. A second, in a clean environment, had only the edited weights and the edit file. A third compared the bits.

| Edit | Numbers from | Weights kept in | File | Weights moved | Matrices restored |
| --- | --- | --- | ---: | ---: | ---: |
| Plain cut `r2b4`, nearest step | state tracking #3 | BF16 | 484,277 bytes | 4.4% | 120 of 120 |
| Plain cut `r2b4`, step by a fixed hash | state tracking #3 | BF16 | 484,277 bytes | 14.6% | 120 of 120 |
| Sine of the weights | made up | BF16 | 341,653 bytes | 78.1% | 120 of 120 |
| Tanh of the weights | made up | float32 | 341,655 bytes | 64.6% | 120 of 120 |

The file says how it was written, holds its own sine table and carries a checksum, so the undo needs no settings. Nothing else is kept. The price is a looser copy of the cut than ordinary rounding with a record gives: [the comparison](../weights_only/BF16.md).

**Working memory.** Editing one random 3072 × 2304 matrix took 121 MB more at its peak in BF16, and 156 to 172 MB in float32. The weights themselves don't grow.

## Can one such edit hold two skills and switch between them?

**Not by itself, so we stopped this idea.** A sine or tanh of the weights is worked out once, when the edit is written. After that each matrix is an ordinary matrix, with one fixed rule for every request. It can serve two adapters that read different directions of its input, but it can't change its rule from one request to the next. Switching has to come from outside, by writing again, or from the curves that the model already has between its layers: in a made-up two-layer test, plain cuts alone switched that way with an error of 0.039.

We compared this on one made-up 24 × 32 matrix with two made-up adapters. Error is the mean of the two tasks' relative squared output errors, and lower is better.

| Way of holding both | File | Adapters use different directions | They share the same inputs, plus one cue |
| --- | ---: | ---: | ---: |
| Best single plain edit we tried | 189 bytes | 0.026 | 0.540 |
| One sine or tanh edit for both | 737 to 739 bytes | 0.598 | 0.941, tanh only |
| Sine, written again for each skill | 661 bytes | 0.364 | 0.642 |
| Two smaller plain cuts, swapped | 194 bytes | 0.222 | 0.280 |
| Two plain cuts of rank 2, swapped | 250 bytes | 0.025 | 0.020 |

At this size the sine's table and header are most of its file. On all 120 real matrices the sine's file would take 487,669 bytes, and two smaller cuts 486,250.

**We also looked for a job that needs this.** It would be one request that needs two skills at once, where adding both adapters fails. Among the eight adapters we have, we found no such pair, and we didn't test a sum of two real adapters.

## What this doesn't show

- Whether any skill survives in this form. That needs runs of Inkling.
- Whether a sine trained on the job itself would do better. [Copying finished adapters with sines](../weights_only/RESULT.md) did worse than plain cuts.
- Undo across machines or programs. One machine and one version of PyTorch did the real weights. Writing and undoing should use the same one.

Code: [lifting.py](lifting.py), which holds the format, [its tests](test_lifting.py) and [their output](tests.txt), and [the switching comparison](switch_study.py). For the real weights, [real_put.py](real_put.py), [real_take.py](real_take.py) and [their output](real.txt). For memory, [peak.py](peak.py) and [its output](peak.txt).
