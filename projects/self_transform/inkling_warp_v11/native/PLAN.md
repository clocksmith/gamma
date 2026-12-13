# Can the original FP16 projection survive a dense merge with no backup?

This is a separate engineering hypothesis. The main comparison still starts and ends on the specified Q16 lattice. Both use actual weights and measure how the changed model answers. Reversibility of a deployment codec cannot establish a better way to learn than LoRA.

### A restricted alphabet

The CPU loader converts BF16 projection parameters to float, then rounds the two test projections to binary16. Test the premise explicitly. In the finite binary16 bit order, let r(+0)=0, r(−0)=−1 and r(−x)=−1−r(x) for positive x. Every finite BF16 value promoted and rounded to finite FP16 should have a positive-magnitude index in

    0 .. 255 step 1,   256 .. 510 step 2,
    512 .. 1020 step 4,   1024 .. 31736 step 8.

This would give just 4,352 magnitudes including zero. Check every BF16 bit pattern and both signed zeros. If any actual base entry lies outside the alphabet, reject that matrix. A strictly increasing self-bijection on all finite FP16 values still has to be the identity. An increasing injection from a smaller alphabet **into** the full set has room to move. The inverse is defined on its image. It does not reconstruct arbitrary BF16 values that already rounded into the same FP16 cell.

### First attempt

For a nonnegative binary16 shift d up to 0.25 and nonnegative alphabet magnitude x of index i starting at zero, choose the following output ranks. Use an exact sum followed by nearest binary16 rounding (ties even). Leave bits unchanged at d=0. For a negative shift, reverse the signs of input and output.

    positive input: max(r(round(x+d)), r(d)+i)
    negative input: min(r(round(d−x)), r(d)−1−i)

The extra constraint reserves a cell per source near the collision at d. Test every admissible shift against the entire alphabet. Reject any order violation or overflow. If accepted, invert the monotone order, then check re-encoding. A stack stores only active program identities. Remove the old total shift by decoding its image, then encode the surviving total shift. This does not require a sequence of floating subtracts. The current input must be in the known image. Count all lookup tables, regenerated shifts, workspace and masks.

### What can falsify it?

1. A collision, range violation or signed-zero failure kills the corresponding map before any live weight use. Report how many shift rows and adjacent pairs failed. A correction must change the map or domain and be recorded as another attempt.
2. On existing development factors, compare the realized update with the intended real low-rank update. Use the earliest archived three-update factors on all three v10 tasks and sites. No selection by outcome. Compare ordinary FP16 merge followed by subtraction, an untouched FP16 baseline, exact Q16 addition with row scales and the injection. Charge all parameter and auxiliary bytes. Check initial and final bytes on the two pinned half projections, plus the earlier layer 11 if available. Require each relative L2 error in the realized displacement to be at most 10 percent and zero restored bit differences for the injection. Report tiny and zero shifts separately. Save no original weights for recovery.
3. Conditional on passing, freeze a separate development comparison against original resident adapters and their plain floating merges on exactly the same model, cases and calibration. No claim about speed, quality, cross-checkpoint generality or novelty from arithmetic alone. The Q16 training comparison runs first. No access to a disqualified panel's blind data.

[Reversible Model Merging](https://arxiv.org/abs/2510.14163) reconstructs task weights from a shared low-rank basis. The check here concerns the bit string of an overwritten half-precision projection. A guarantee on the deployed bytes says nothing about reproducing a full-precision update exactly.
