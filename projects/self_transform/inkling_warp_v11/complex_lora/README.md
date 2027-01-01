# Learning a complex weight program from real LoRAs

All **198** changes restored the exact starting Q16 codes and row scales. **None of the nine layer-23 targets** met the improvement criterion. An untrained, rounded SVD approximation won every one of the 18 matrix comparisons. The selected rotation had 34.6813% relative error on the second site. Trained translation also had 34.6813% to this precision. The best control by site averaged 29.6874%.

[Design before fitting](PLAN.doc.jsonl) · [Full results](TABLES.doc.jsonl) · [Nine public sources and their spectra](../peft_live/SPECTRA.doc.jsonl) · [Function coefficients and measurements](measured) · [Transfer calculation](verdict.json)

## What did we learn?

We fitted the **actual changes** in two output projections of Inkling 2 Mini, across all nine attention-only adapters. Every numerical target used the complete published factors and scaling. No answers, external activations, or specialist tasks were used. The comparison concerns fidelity to the teacher's weight update. It cannot tell us whether this fidelity improves decisions.

For each matrix we fitted a real and imaginary displacement on adjacent column pairs. A reversible rotation uses the half-angle tangent to determine both integer shear coefficients. A harmonic extension adds independent sine shears, one conditioned on the result of the other. A radial extension can change the proposed displacement's magnitude and phase as well. A separate field control retains those last two degrees of freedom while avoiding dependence on the existing weight. Each active operator has its own analytical inverse on the accepted integer states. Passing both overflow checks and replaying the same decoder matter. Reinterpreting the original BF16 weights as the Q16 start is a separate, lossy conversion.

The training loop differentiated all the way through the operator to its two factor arrays, their component scales and the active function parameters. Rounding used a straight-through derivative. The final rank-eight translation ended worse than its initial four-bit SVD approximation on all eighteen matrices. That is direct evidence of a fitting problem. Changing the shape of the function while keeping this update rule did not solve it. In particular, a win over this trained translation alone would have been a weak comparison.

Each application used a 21,760-byte packet. The arrays cost 21,504 bytes regardless of the rank–precision choice. The other 256 bytes include metadata, coefficients, padding and a checksum. The original 512-byte goal remains separate. One tested site is a 2,304 × 3,072 projection with 7,077,888 weights. We held its Q16 codes in memory and predetermined every intermediate bound before writing. Every inverse re-decoded the packet and used the edited weights, scales and a reference digest. No backup projection was used. The CPU path depends on the floating-point and trigonometric implementation. It establishes exactness on the tested backend. It makes no cross-device or GPU timing claim.

## Reproduce

Run the model-free recount with `bash verify.sh`. Set `WITH_TENSORS=1` for small reverse-mode, transcript, range and scalar-reference tests. To redo the fits, use the supplied checkpoint directory and a fresh output folder. The user-selected public files are read in memory from pinned revisions. This study archives neither third-party weights nor compressed derivatives.

~~~sh
export MODEL=/absolute/path/to/inkling-2-mini-text-bf16-af32
export PYTHONPATH=../peft_live:../peft_check
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
python3 -B fit_real.py --public-factors --out /tmp/inkling-cx-replay
python3 -B compare_cx.py /tmp/inkling-cx-replay
~~~

The Mac run read the two projection byte streams over the owner's local mesh from the provisioned Jupiter model, in the order 17 and 23, using the same `matrix.py` reader and its optional pipe mode. The driver verified both matrix digests. The live model and the non-attention weights never moved. Numerical libraries can change a fitted packet. Compare the measured errors and individual hashes rather than expecting a portable factorization or identical timers.
