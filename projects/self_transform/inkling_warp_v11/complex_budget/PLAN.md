# Which part of a complex transform is worth keeping?

The [first back-training attempt](../complex_lora/README.md) left the trained linear approximation worse than its own initial values in all 18 comparisons. A near-tie with it is insufficient. Test a different search problem. Instead of differentiating through rounding, allocate finite codes and solve for their best responses in the residual. Move the complex transform to the coordinates of the learned change, then test whether it needs to touch the original weights.

## Fixed evidence

Use all nine complete public adapters at 17 and 23 for exploration. Hold layer 11 apart until the design, decoder bytes and decision rule are pinned. That layer is executed three times. Its source and spectrum are already public. It is a new application of the method to a different projection in these same adapters, never an independent sample of tasks or unseen publishers. No human answer labels, model logs or calibration prompts.

Use the same 21,760 bytes per matrix as the previous study, including every active quantizer index, scale, code, angle, checksum and base identifier. Decode from the packet alone given the starting row scales, shared algorithm and explicitly priced codebooks. No entropy model, replay, opaque library of previously learned directions or per-adapter dictionary. Each rank-one factor gets a whole number of bits per real coefficient, 1 through 6. Sum at most 32 such bits across at most 28 terms, counting both sides. Omitted components cost zero payload. Each active term stores two binary16 scales and two one-byte shape and rate identifiers. The last 24 descriptor bytes can represent a phase per attention head. The fixed header and checksum consume 64 bytes.

## Alternatives and attribution

1. At constant four bits per scalar, use the existing rank-eight SVD baseline. Include the rank-four signed-byte SVD reference. Score each on the same base.
2. Allocate bits using a dynamic program on the SVD components, with uniform signed scalar codes and separately fitted scales. Minimize the sum of errors for individual rank-one terms, then measure the actual total error including cross-terms. This separates nonuniform allocation from all new transforms.
3. Give scalar coding both uniform and nonuniform levels. Include Gaussian and heavier-tail levels. Add a strong vector control with the same rate budget, including the 241-point eight-coordinate code from the routing work at one bit per scalar and a four-coordinate vector code at two bits. Count each shared representation separately.
4. Extend the same solver with complex quantizers. Pair adjacent coefficients. Try concentric phase constellations and analytic radial companding of a two-coordinate grid. A bounded phase twist depends on squared radius. These decoders couple real and imaginary parts. No element of the weight matrix is read to decide which constellation to decode.
5. For the strongest fitted factor packet, use the same coefficients in two in-place realizations. The plain path unrotates the proposed field outside the weights and adds nearest integers. The phase path uses integer Cayley lifts on the **actual pair**, adds a translation in transformed coordinates and unwinds the lifts. Compare the exact rounded outputs on the same Q16 grid and invert every applied program. This comparison isolates executing the rotation on the resident weights. If field-only translation retains the gain, credit the factor codec accordingly.

Fit a quantized response by alternating the two sides. Holding all other terms fixed, the minimizer for one unrestricted factor is the residual applied to its partner divided by the squared norm of that partner. Compute this exactly from small factor products. Try each allowed code family at its assigned bit rate and fit a scalar amplitude by least squares. Keep the previous choice unless the full block objective decreases. Use the same iteration budget for all participating methods. Save actual objective traces. Costs include search, finite tables and state verification.

## Decision before testing on layer 11

A useful geometric signal requires at least 1% relative reduction of the actual update error compared to the strongest tested alternative without complex coding, in every one of the seven source groups, taking the mean log ratio inside a group. Require all nine restorations. A gain from allocation alone, or a gain over the first straight-through run alone, does not pass. A benefit from rotating live weights additionally requires beating direct translation with the identical decoded field, after rounding. Report the two separately. A failed gate retires this comparison. It cannot be changed by choosing another error measure after the fact.

A gain on the approximation problem by itself cannot establish a competitive on-task specialist, an advantage over every vector quantizer, or autonomous self-editing. Assess those questions with different evidence.
