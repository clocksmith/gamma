# Which part of the adapter bought the extra answer?

On the archived square-image question, the omitted columns alone corrected the answer. A full-width linear map acting on activations also corrected it. The adapter contained no changes to any gates, earlier layers or recurrent sites. A separate paired development test found no decisions gained by adding a second nonlinear shear. An isolated switch test met the 20 ms limit. None of these findings demonstrates an improvement in editing strategy.

[Archived item](audit.json) · [Paired screen](screen.json) · [Calibration](calibration.json) · [Switch test](switch/README.md) · [Reproduction](REPLAY.doc.jsonl) · [Working paper](../manuscript/working.pdf)

## Where the eighth answer came from

On v8 missing-5-1, “A square image. Number of pixels?”, YES means information is missing. A side length in pixels would suffice. A square alone imposes only the equality of width and height. The earlier account omitted that four retrieved examples fixed it too. Their archived margin was +0.093, versus −1.799 on unedited Q16. The adapter scored +1.625. In the eight-item missing-information block it got eight right, retrieval five, and the weight programs seven each.

The regenerated adapter matches the archived 21,768-byte payload by SHA-256. Its two tensors are A and B of the same layer-23 attention output projection. The blocks 0–5 and 6–17, the projections q, k, v and the output gate contain zero adapter parameters. Dropping any of those groups leaves exactly the original adapter. Dropping the 18–23 block or the output projection removes the whole edit. This is a structural ablation. We did not execute empty interventions. The adapter can still depend on features computed earlier.

Both v8 fits used the same eight supports, normalized pair differences projected off the mean, a common readout direction, and two signs ranked by binary log probability. The v8 rank-one adapter was fitted in closed form. Neither method used a gradient trainer. On CPU we held the actual adapter output factor fixed.

| Intervention on the square question | CPU YES minus NO |
|---|---:|
| Unedited Q16 | −1.8001 |
| Retrieved examples | +0.1338 |
| Constant output shift from positive supports | +3.3229 |
| Full linear activation update | +1.6232 |
| Same update merged into weights | +1.6232 |
| Keep the selected 88 of 3,072 columns | −0.4492 |
| Keep 88 and renormalize to the original norm | −0.0204 |
| Keep the other 2,984 alone | +0.2886 |
| Integer translation | −0.0198 |
| Rotation and translation | −0.0411 |
| Rotation, sine and translation | −0.0586 |

The 88 entries carry 57.42% of squared input-factor energy. At the last position their signed dot contribution was 0.386 of 1.018. The remainder contributed 0.632. This explains the miss at this site without inferring where a concept is stored. The same-norm restriction and integer translation differed by only 0.00061 logit units. The relative final-feature changes were 0.167% for sine versus translation and 0.101% for sine versus rotation, including movement recalibration. The activation calculation adds B(Ak) before the convolution. Its equality to a merged rank-one update follows from distributivity. The constant offset is a separate, untuned diagnostic. These controls explain one observed decision. Neither is an independent replication.

## New CPU screen

The [protocol](PROTOCOL.doc.jsonl) uses four support pairs and twelve developer validation pairs. Binary forced choice removes output formatting. It does not exclude lexical shortcuts. We screened whether approval **or rejection** was logically settled, which reverses the meaning of YES relative to v8. The projection and final tail are on CPU with a cached prefix. An optimized CPU prefix changes summation order. On the two archived prompts the largest observed shift against the original CPU prefix was below 0.001 logit units. CPU and native GPU scores differ.

| Method | Correct / 24 | Complete pairs / 12 | After exploratory support offset |
|---|---:|---:|---:|
| Unedited Q16 | 13 | 1 | 15 |
| CL01 translation, rotation, sine, or sine without rotation | 13 each | 1 each | 16 each |
| Two successive sine shears | 13 | 1 | 16 |
| Closed-form full-width rank one | 13 | 2 | 16 |
| Constant activation shift | 13 | 3 | 16 |
| Four retrieved examples | 15 | 5 | — |

Every unadjusted reversible program repeated every baseline prediction. An oracle over these actions repairs 0/11 errors. The base answered NO on 23/24. The numeric headroom and retrieval checks passed, but the mandatory bidirectional error check failed. The separately authored [64 records](SEALED.sha256) remain unopened. The v8 72-item holdout remains closed too. This is observed development parity and says nothing about population equivalence. Self-selection stays closed.

Retrieval repaired four decisions and broke two. It recognized that an explicit child payment overrides an inherited value. It lost the correct conclusion on a denied registration with unknown age. See [all labels](dev.json) and [individual fixes and losses](screen.json). The developer key for pairs 4–9 was corrected before scoring after noticing an alternating-index shortcut in its authoring script. The input text and fitting examples stayed unchanged.

[Exploratory follow-up](FOLLOWUP.doc.jsonl) used only the eight fitting examples to estimate one logistic intercept per method. All edits and the unedited model already ordered the same nine pairs correctly, despite producing few complete pairs. The intercept moved more decisions than the second sine. This use of CL02 denotes only a sparse two-shear ablation. It does not implement a dense-plane rotation. The perturbation depends nonlinearly on the weights. Each resulting projection remains linear in its input. The 500-byte packet and shared v8 scales, row and table are unchanged in size. CPU diagnostics materialize dense matrices and cache 408,576 bytes per prompt. Only the isolated device study tests switching without a weight backup.

## Can a compact generator recover the direction?

[Projection study](basis/README.md) · [Joint energy](basis/joint.json)

We applied the proposed 85% floor before building the dense codec. Orthogonal matching pursuit used real archived fitting keys and local loss derivatives through packed experts, including all three uses of layer 17. At layer 23, 24 query-projected embedding atoms retained only 12.78% of missing-information direction energy. The best input dictionary used value projections, at 22.30%. Readout atoms reconstructed 81.57% of the output direction.

For a unit rank-one target u dᵀ and fixed selected output and input spans with orthogonal projections P and Q, the least-squares projection is (Pu)(Qd)ᵀ. Its squared Frobenius norm is ‖Pu‖² ‖Qd‖². Even combining the best **selected** spans independently with 24 atoms per side, the reconstructed matrix accounts for 18.19% on missing and 15.53% on deadlines at layer 23. At layer 17 this falls to 3.90% and 2.31%. These are post hoc geometric diagnostics. They do not predict task accuracy, bound all possible dictionaries, or account for quantization. The same VJP measured against a different direction can yield a different target.

No tested basis reached the stated floor. No dense codec, multi-row serving change, new GPU quality trial, or autonomous selection ran. The earlier isolated timing result involved only fixed-row CL01. No inference about the switch cost of a synthesized direction follows from it.

The optimized switch result preceded the revised basis rejection rule. The CPU basis test used no GPU. Both experiments leave the performance of a compact dense implementation unresolved. For the row-specific case, each operation would need a validated row slot during both preflight and commit. The two-program removal sequence uses three operations, and removal under two surviving programs uses five.

## Does the new task have room for a trained adapter?

[Four-way evaluation](quads/README.md) · [Every changed answer](quads/changes.json) · [Sealed test digests](quads/SEALED.sha256)

No. On 64 validation cases, both terminal projection baselines scored 56 and the gradient-trained adapter scored 54. All got 8 of 16 complete groups. At most 12.5 percentage points remained, below the required 20 even with a perfect classifier. A recurrent-site sweep could not rescue eligibility on this sample. We measured recurrent gradients, but did not train alternative sites or open the 96 blind cases. We have no comparison of trained L11, L17 or message-gate adapters.

The adapter correctly recognized that a balance before a 25-euro donation can be inferred from an 85-euro ending balance. It rejected two directly supplied final counts, 56 bolts and 39 brushes, and treated an orchard's starting stock as enough to infer the unknown remainder.

## Next falsifier

Use genuinely ambiguous and contradictory records for which simple “missing word” rules disagree with inference. First demonstrate room for improvement in both directions and a working positive control on a new development screen. Separately, the [fitting-input ledger](basis/bytes.json) suggests testing whether replaying actual prefixes can preserve input directions. Shared-prefix and suffix accounting leaves 256 bytes of prompt data for missing information and 402 for deadlines, **before** decoder, model binding, coefficients or workspaces. This only prices token IDs, lengths and labels. It does not solve the output-direction problem or demonstrate a working specialist. At recurrent sites regeneration would also need an edit-invariant path.
