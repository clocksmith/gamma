# Can a complex program compress a trained update better than low rank alone?

Test actual public LoRA weights before another task screen. The [payload study](../peft_live/SPECTRA.md) found very different singular spectra across the nine compatible adapters. All sites, metadata and aggregate spectra are already known. No function in this study has yet been fitted to their matrices. This is a development experiment on **representing learned changes**, not independent evidence of learning the original skills. It uses no text from the adapters' specialties.

## Objects and objective

Take the complete attention output update (alpha/r) BA at the recurrent layer 17 and at layer 23 for each admitted adapter, regardless of rank. The two actual BF16 checkpoint matrices are quantized as in [the public model session](../peft_live/PLAN.md). Target the real learned change in physical units. Report the relative Frobenius norm of the difference between the installed change and the target. This loss is also the relative root mean squared projection error for isotropic unit-covariance inputs. Real activations need a separate experiment.

An uncompressed direct integer merge rounds each displacement to the nearest code within its row. When accepted it minimizes this objective over the whole row lattice. A transformation cannot beat that floor. Instead fix a cost of **21,760 bytes per projection**, including all site-specific parameters, schema, base binding and packet integrity. This relaxes the earlier 512-byte goal explicitly. It buys eight signed four-bit components per matrix entry of each factor, with 256 bytes remaining for metadata. No stored input prompts, dense corrections, raw teacher factors or backup on undo. The teacher, SVD and gradient workspace are fitting costs. Report ordinary packet sizes and every shared dependency.

## What is complex here?

Pair adjacent **weight columns within a head** as x + iy. A rank-eight field predicts two translations per pair. Read the field in units of the target RMS, as a + ib. The real controls can use all eight components. Complex programs vary the following choices independently.

1. **Translation**. Add the predicted real and imaginary components, measured in units of the row's code step.
2. **Cayley**. Before translating, use three integer shears with a bounded learned half-angle tangent t, modulated by the two predicted components. Derive the second coefficient as 2t/(1+t²) from that same t. This is a coordinate-plane rotation before rounding. Measure the actual rounded change.
3. **Harmonic**. Add two alternating bounded sine shears with separate learned amplitudes and a learned frequency. Each uses the surviving coordinate at that step. Undo in reverse order. No approximation of the inverse by applying a negative forward displacement.
4. **Radial**. Learn a bounded change in magnitude and phase of the predicted pair as a function of its squared radius, then apply the Cayley and alternating shears. The radial term is a function of the compact field. It does not need to be invertible. The live weight map does.

A translation-only fit, rotation-only extension and harmonic extension isolate the stages. Also fit the radial transform of the predicted displacement without any weight-dependent shear. This last control is important. It can be decoded entirely outside the weights. A genuine benefit of using the old weight requires beating that control too. Each resulting linear projection still acts linearly on its input. An increase in the rank of the update need not improve decisions.

## Back-training

Start from the balanced thin SVD of the full published update computed via two QR factorizations. Include the best real rank-eight approximation as a mathematical reference. Compare with direct half rank two, signed-byte rank four, four-bit rank eight and four-level rank sixteen. Use per-component scales on both factors. Four-level codes use symmetrical odd multiples. The trained linear controls at ranks four, eight and sixteen see the same data, optimizer steps and samples as the complex fits. An exact real rank bound does not apply to a rounded or nonlinear field.

For every learned family minimize normalized displacement squared error by reverse-mode differentiation through the actual forward rounding, with the straight-through derivative only at rounding. Use 96 Adam updates, a fixed cosine schedule, 96 rows and 128 column pairs per update, paired batches across all fits. Train both factors and their scales. Optimize the active function coefficients separately. The initial matrix, all coordinates of the target and losses on these slices are fitting data. No task labels, generated answers or evaluation activations enter optimization. Use the last update only. Keep initial linear baselines too.

## Prospective comparison

Use all nine layer-17 matrices to choose a single complex family by lowest mean relative error among Cayley, harmonic and radial with shears. Use the same frozen fitter for each new matrix. Do not change the chosen family after seeing layer 23. For each layer-23 matrix compare it with the minimum error among **all** equal-budget linear and displacement-only alternatives, even if a different control wins at each site. A transfer signal requires at least 1% relative error reduction in every independent source group, using the mean log error ratio for the three harness-hub adapters as one group and the other six separately. Seven wins have one-sided sign probability 1/128 under independent fair signs. These public adapters share a model. This is a descriptive gate, with no general population claim. Report every score and learned function, including failures. The per-site oracle over complex arms is post hoc and cannot rescue the selected arm.

For every installed packet run a complete read-only overflow preflight of all intermediate pairs before any write. Apply on the actual Q16 codes, measure the physical error and changes, discard working fields, decode the packet anew and invert to the starting SHA-256 over codes and scales. No persistent weight backup. Measure construction, fitting, validation, forward, inverse, digest and transient memory. No GPU speed prediction. A deployment error retires that configuration. Exact inversion on one CPU implementation does not establish cross-device bit agreement.

Even a positive result would be about matching trained updates under this budget. To establish practical superiority requires real held-out decisions, retention and matched deployment costs against a strong codec, the original unmerged adapter and the best applicable non-weight method. None of the earlier blind sets can be opened by this diagnostic.
