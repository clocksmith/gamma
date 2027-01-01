# A small gain from complex codes and a penalty for rotating live weights

On all nine real adapters at the reserved layer 11, paired phase codes reduced error compared with the best of seven controls at the same per-site packet size. Only **one of seven** publisher groups cleared the [required 1% relative improvement](PLAN.doc.jsonl). All seven were required. This configuration fails its transfer test. It remains useful for understanding which part of the computation matters.

The two best representations use an angle per attention head to turn the **update factors** before coding, then decode and undo that turn before adding the update to the resident weights. The difference is the alphabet available to the factors. On the reserved matrices, 96 of the 254 left and right factors selected a new phase code. All 96 used concentric rings. None selected the sinusoidal phase twist. The analysis counts factor vectors, not bit positions.

| Same 21,760-byte budget per projection | Mean relative error at 11 |
|---|---:|
| Rank-eight SVD at four bits | 45.8834% |
| Uniform levels with adaptive allocation | 42.5796% |
| Nonuniform scalar levels | 40.3315% |
| Ordinary vector codes with a head turn | 39.8331% |
| Phase codes with a head turn | **39.5917%** |
| Same phase coefficients, rotating the live weight pairs | 39.9108% |

In each of the 27 paired comparisons, rotating the actual weights, translating, and unwinding the rotation gave **larger** error than turning the same field outside the weights and rounding once. An exact inverse does not make intermediate rounding harmless. All 270 installations reversed to the starting quantized digests. The verifier also reproduced the 36 earlier four-bit and eight-bit reference digests. No recovery of the unquantized base is implied.

[All fits and timing](TABLES.doc.jsonl) · [Methods and implementation freeze](DECISION.doc.jsonl) · [Independent decision](verdict.json) · [Per-site selection](measured/selection.json)

## Limits and reproduction

This measures error in approximating public LoRA updates. It measures neither generation quality nor superiority over the uncompressed adapters. The same publishers occur on every layer. The seven group ratios are descriptive. A richer ordinary vector quantizer could also realize the two-dimensional ring alphabet. The additional shared codebooks cost 5,440 bytes over the ordinary vector family. Expanded factors, row scales, runtime code, verification and preparation are separate costs. The row grid uses a peak code of 16,384 per row. No full clean copy is read to invert a program.

Run **bash verify.sh** to recount from numeric receipts without a checkpoint or network connection. **WITH_TENSORS=1 bash verify.sh** also verifies the alphabet bytes, a scalar implementation of the three shears, encoder and decoder corruption checks, exhaustive toy rate allocation, rejection on the final coordinate, and full-sized fitting on synthetic arrays.

For fresh measurements set MODEL to the already provisioned BF16 checkpoint and use the environment below from this directory. The script reads the three projection tensors and verifies their digests. The nine pinned public factor files are downloaded into memory. The recorded fit used the versions in [timing.json](measured/timing.json). Different numerical libraries can change thin SVD signs or values close to assignment boundaries. Record changes instead of rewriting the reference.

~~~sh
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
export PYTHONPATH=../complex_lora:../peft_live:../peft_check
python3 -B run_budget.py --public-factors --out local-repeat
python3 -B report_budget.py local-repeat
~~~

An alternative with **--pipe** reads the three verified matrices on standard input in the order 17, 23, 11. The timed fitter ran on macOS with the matrices streamed in from the checkpoint host. Only numeric measurements and digests are archived.
