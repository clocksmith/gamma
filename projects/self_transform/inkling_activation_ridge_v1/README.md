# Reversible Inkling specialization is parked

Owner decision on 2026-12-12 for `sol-self-transform-research@mac`.
**No Jupiter campaign. Neither Rung 3 nor Rung 4 was earned.**
This decision supersedes the scheduling language in the
[frozen protocol](PROTOCOL.doc.jsonl). The CPU reference and its
[synthetic qualification](qualification.json) remain unchanged at
`af6baec7819ee5148d26ff10914299d796c44a77`.

## Reopen condition

> Reopen only if a mechanism produces layer-specific, ≤ 512-byte self-contained directions with higher task alignment than PRNG seeds without computing full gradients that Reset LoRA can use directly.

Require evidence for the decoded edit. Compare against seeded directions
at the same sites, perturbation norm, feedback and compute budget on separate
examples. Report actual target loss changes from identical prefixes and
corrected and broken decisions. Count every skill-specific byte needed to
apply and undo the edit, including addresses, strengths and any basis.
Verify exact rollback from the program and common base in a fresh process.
A free GPU window, additional seeds or a better uncompressed fit cannot
clear this condition. Reopening research would still require separate
owner approval before any Jupiter run.

## Why the two available paths fall short

1. **Seeded directions and scalar feedback.** Reploid demonstrated useful
   generation gains by scoring perturbations of seeded rank-one adapters.
   That establishes a baseline. We have no evidence that an evolving
   proposer finds better directions within the compact program budget.
   [Forward-only v1](../forward_only_v1/README.md) tested one call allocation.
   Evolution tried three radii while the frozen controls tried nine.
2. **Full gradients.** A gradient can guide the choice of a compact edit,
   but also gives a reset optimizer the same information. In the
   [sensor study](../lattice_subspace_v1/README.md) reset Adam beat the
   evolving subspace in 24/24 development streams. That result concerns
   one sensor network. It does not establish a general bound or an Inkling
   LoRA ranking.

The last-layer CPU proxy bridges neither gap yet. In constructed tests the
same direction became harmful when the downstream map reversed. In a
separate case the dense edit fixed an error and the 506-byte packet missed
it. No Inkling inference ran for this protocol.

## Reference costs

[Reploid's held-out comparisons](https://github.com/clocksmith/reploid/blob/102d142224e1a408b751e69cabc39f1db150cb8a/docs/evidence/inkling-adapter-studies/README.md)
used ten coefficients with seed 1789368711. Elapsed training time below
uses the recorded start and finish timestamps. Both budgets were 20 minutes.

| Training receipt | Correct out of 24, base → LoRA | Score calls | Elapsed seconds |
|---|---:|---:|---:|
| [Strict range string](https://github.com/clocksmith/reploid/blob/102d142224e1a408b751e69cabc39f1db150cb8a/docs/evidence/inkling-adapter-studies/strict-range-string/training.json) | 2 → 18 | 140 | 533.872 |
| [Tensor byte range](https://github.com/clocksmith/reploid/blob/102d142224e1a408b751e69cabc39f1db150cb8a/docs/evidence/inkling-adapter-studies/tensor-byte-range/training.json) | 4 → 15 | 78 | 357.537 |

Both receipts record 2,218,848-byte adapter exports. The seeded generator
can reconstruct the factors. A sub-32-byte in-place Q16 program preserving
generation quality and restoring Q0 exactly remains unverified.
