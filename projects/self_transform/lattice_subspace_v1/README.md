# Evolving the basis helped after a shift. Reset Adam won every stream.

**Stop at development. Neither novelty gate passed.** With six support gradients per episode, the evolving basis reduced mean post-shift query loss 39.6% versus freezing the basis at the fork. It lost to reset Adam in all 24 streams and to the coordinate method in 20. Reversible integer updates restored the original quantized state exactly. The standalone programs missed both accuracy targets. No fresh 48-seed study or Inkling promotion.

[Protocol](PROTOCOL.doc.jsonl) · [Frozen CPU implementation](lattice_subspace_mve.py) · [Exact rollback and decisions](first/gate1.json) · [Shift results](first/gate2.json) · [Episode records](first/streams.json) · [Runtime](first/run.json)

## 1. Standalone edit programs

The [earlier HAR result](../activity_programs_v1/README.md) used a single linear nearest-centroid head. There was no frozen two-layer MLP in that result. We reused its exact center, original participants, coordinate packets and selected dense controls. Each weight row received its own FP32 scale and signed int16 values. All original controls fit the common grid. Converting the head from its old 1/256 grid changed **zero** decisions on 2,286 validation and 2,947 previously scored test windows.

Each 26-byte packet stores a version, seed, target offset, dimension and 16 signed coefficients. The fixed generator uses seeded sign diagonals and sampled Walsh columns plus signed class contrasts. It reconstructs rank-one terms from the packet. This implementation materializes a truncated basis during application. It does not require an external learned dictionary. It uses a smaller allocation than the 200-byte ceiling. The study tests this parameterization, leaving other uses of the remaining bytes open.

| Split and skill | Original | Coordinate | Dense | Walsh | Walsh share of dense gain |
|---|---:|---:|---:|---:|---:|
| Validation motion | 717/1,006 | 935 | 956 | 862 | 60.7% |
| Validation posture | 1,077/1,280 | 1,172 | 1,220 | 1,055 | −15.4% |
| Seen test motion | 1,003/1,387 | 1,250 | 1,305 | 1,120 | 38.7% |
| Seen test posture | 1,350/1,560 | 1,400 | 1,491 | 1,302 | −34.0% |

The two validation baselines already exceeded the proposed 65% ceiling. These are diagnostic comparisons only. On the seen test, the motion program repaired 207 decisions and broke 90. The posture program corrected 84 and broke 132, including 58 previously correct lying windows classified as sitting or standing. The coordinate program had recovered 35.5% on posture. The new program moved that result in the wrong direction. All subject-paired one-sided adjusted p-values for Walsh superiority were 1. The reused controls had the same four validation opportunities but different fitting costs.

### What rollback proves

An inverse regenerated from the immutable packet restored the 6,744-byte table and 24 scale bytes. Both orders of composition agreed. Removing the first edit left exactly the second, and the symmetric check also passed. The selected skills modify disjoint rows. A separate stress check applied 20 programs to the same rows and removed the even-indexed programs before the odd-indexed ones. Final state SHA-256 in all paths was `4c6e1ee657cf1237dd473cc638747d2ea935f60dece44cfbc7213785dbd569a9`. The overflow control refused the entire update before writing.

We veto signed overflow instead of allowing a wrapped numerical weight. On the admitted subset this agrees with modular addition. Unrestricted compositions can leave that subset. Out-of-order removal also requires reproducing exactly the same delta. A changing dictionary must be versioned or kept until undo. The actuator uses row scratch and regenerated factors. It does not establish zero transient memory or exact recovery of preconversion floats. A uniformly spaced grid loses resolution for sufficiently small weights.

## 2. Matched fork under a sensor shift

A separate synthetic-shift study used a newly fitted 561→16→6 tanh network. It uses raw inertial triads to form 558 pooled features and three magnitudes. Rotation commutes with mean pooling, so the implementation rotates pooled triads. It does not rotate arbitrary triples of the earlier 561 UCI descriptors. A uses upright locomotion. B combines halves of two different posture windows and classifies the destination after a persistent 35–60° rotation. These are constructed transitions. UCI HAR has no corresponding observed transition labels here. Six B participants recur across seeds. These are paired development screens, with no claim of independent subjects across streams or real wrist transfer.

The new Q16 base changed 1 of 2,286 decisions (0.044%) versus its FP32 weights, with zero net accuracy change. Its upright panel started at 53.62%, its shifted panel at 34.11%. Each of 24 streams learned a basis over 16 episodes, forked and processed 24 more. C and B3 started with identical capture on every fork. C uses the first support gradient to update the next episode's dictionary and five to fit the present coefficients. The frozen bases receive six fitting gradients. B1 makes eight coordinate edits per gradient. Reset Adam and continual Adam share an independently tuned learning rate of 0.01. The continual comparator carries moments and weights only after the fork.

| Arm | Mean query log loss ↓ | Accuracy | Streams where C won | Adjusted p for C | CPU seconds |
|---|---:|---:|---:|---:|---:|
| B1 coordinates | 1.187 | 53.34% | 4/24 | 1 | 1.569 |
| B2 fixed Walsh | 1.574 | 46.02% | 20/24 | 0.00309 | 0.532 |
| B3 frozen learned basis | 2.201 | 37.04% | 24/24 | 0.000000298 | 0.539 |
| B4a reset Adam | 0.700 | 71.76% | 0/24 | 1 | 0.237 |
| B4b continual Adam | 0.370 | 84.46% | 0/24 | 1 | 0.236 |
| C evolving basis | 1.328 | 52.47% | — | — | 0.496 |

The full network forward and backward matrix products total 2,187,648 multiply-adds per arm per episode, with 18 support and 24 query windows. Optimizer, projection, power iteration and undo work differ. The comparison matches gradient calls and network products only. It does **not** establish identical total FLOPs. The clocks include branch-specific adaptation, materialization, rollback checks and query evaluation, excluding shared data preparation, tuning and prefix work. The Adam controls start from the same dequantized Q0 and update floating-point weights. The lattice methods regenerate integer updates. Continuous coefficients are fit with Adam and bounded using tanh in the shift test. The standalone test uses a diagonal curvature bound. Neither comparison demonstrates a general solver ranking.

C returned to the identical Q0 after each episode. Its upright and six-way panel accuracies remained 53.62% and 68.17%. Continual Adam ended at 3.26% and 30.89%. Reset Adam can discard its adapted copy, avoiding cumulative drift too. Restoration protects base behavior and says nothing by itself about retaining the ability to relearn A.

The eight rank-one slots per matrix require **38,464 bytes** for FP64 factors and usage counters per learned dictionary. A second dictionary can coexist during replacement. The network itself occupies 18,144 bytes plus 88 scale bytes. The 16 coefficient bytes per episode alone cannot reconstruct a learned edit. B1 records 192 bytes of locations and signs under a fixed schema. This Python development harness uses temporary dense arrays and floating-point heads while fitting. No end-to-end memory saving was demonstrated here.

## 3. Did gradient capture predict recovery?

![Capture and recovery by basis](capture.png)

The pooled Spearman correlation was **0.459** against the 0.80 threshold across 1,728 basis-episode pairs. Within C it was 0.303. All 576 episodes had positive reset-Adam query gains, so no denominator was excluded. The denominator is an observed six-step dense gain. A ratio above 100% is possible. [Points](first/points.json) · [Original plot](first/capture.svg).

Two mathematical distinctions matter for interpretation.

- A finite-format pigeonhole bound needs a specified displacement, error tolerance and interval. It can rule out a uniformly accurate bijective translation on that interval. It cannot rule out all dense reversible transforms. A bijection has no collisions by definition. The test does not establish an explanation of the earlier BF16 result.
- Gradient capture omits curvature. For a quadratic with gradient (1, 1) and a basis spanning the first coordinate, capture is 1/2. With Hessian diag(1, 100) the best subspace update achieves 100/101 of the full loss decrease. With diag(100, 1) it achieves 1/101. The same capture can correspond to very different recoveries. Stationarity alone also does not prove that further adaptation is useless.

## Reproduce

Source freeze `c2fb41ba0669ffda51f8d1ef68237f21a63f3429`. Use the repository layout including the sibling activity_programs_v1/validation files and the supplied [UCI HAR archive](https://archive.ics.uci.edu/dataset/240/human+activity+recognition+using+smartphones) by Anguita et al. Set `HAR` to the archive path. The runner checks its SHA-256 and the existing validation lock. Python 3.13.2, NumPy 2.2.3 and SciPy 1.15.2 on Apple Silicon. The first execution took 6.09 seconds internally, 6.49 seconds including process startup, one CPU thread, zero paid calls. A fresh-process replay matched both reports excluding clocks and reproduced the streams, points and SVG byte for byte.

```sh
shasum -a 256 -c FREEZE.sha256
shasum -a 256 -c RECEIPT.sha256
python3 -B -m unittest test_mve
python3 -B verify.py
out=$(mktemp -d)
python3 -B lattice_subspace_mve.py "$HAR" "$out/replay"
python3 -B verify.py "$out/replay"
cmp first/streams.json "$out/replay/streams.json"
cmp first/points.json "$out/replay/points.json"
```

Only the optional three-panel rendering in panels.py requires Matplotlib.
