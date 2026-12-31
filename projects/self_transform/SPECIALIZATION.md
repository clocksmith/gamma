# Specialization method

[Goal G4](README.md#g4-specialization) defines the winning conditions.

## Replace one specialist

Pick a behavior from the [capability shortlist](lora_function/ADAPTER_RANKING.md#capabilities-we-are-after),
then pick its teacher from the [64-adapter inventory](lora_function/ADAPTER_RANKING.md#ranked-candidates).
A useful capability can be better task performance or the same quality at lower cost.
Adapter ranks estimate ease of distillation, not verified benefit. Variants and controls do not count as separate capabilities.

1. **Locate the skill.** Start with a LoRA that fixes real mistakes.
   Compare the full adapter, the suspected updates alone, and the adapter
   without them. Remove and restore groups of updates to find which ones
   carry the repairs.
2. **Measure what changes.** Feed the same input tensor to the original
   and adapted layer. Record the difference in outputs for each recurrent
   visit. This is the target for the function.
3. **Fit several reversible functions.** For example, pair two integer
   weight codes. Keep `x` fixed, add `round(a × sin(b × x))` to `y` and
   subtract the same integer to undo. Reject overflow. Try cosine, tanh,
   arctangent and compositions too. Allow row and column coefficients.
   Compare with translation, rotation and quantized low-rank edits at
   the same storage budget. Remove the nonlinear term and refit to
   measure its contribution.
4. **Take the LoRA out.** Apply the function to stock weights. Measure
   layer error on held-out inputs, then let Inkling generate complete
   answers on fresh blinded requests. Count which LoRA repairs survive
   and which correct answers break. Match prompts and thinking budgets.
5. **Decide whether to keep it.** Compare with the source LoRA and the
   [full rival set](INTENT.md#standard-rival-table), including warm examples.
   Require better quality at equal total cost or equal quality at lower
   total cost. Report the function’s size alongside the LoRA’s, counting
   every coefficient, index, lookup table and undo record.
   Report quality and cost together for each capability. Set a minimum
   savings cutoff only if a deployment budget, break-even calculation, or
   measurement uncertainty justifies it before fresh answers are opened.
   The Swift screen's 25% cutoff is historical, not a stop rule for Swift
   or a requirement for other G4 capabilities (owner, 2026-12-20).

## Switch, combine and scale

- **One skill.** Activate it mid-chat, switch jobs, return to a fresh
  request and remove the skill.
  Test unrelated abilities while active. Verify byte-for-byte recovery of
  the deployed weights, including quantization scales, and restore runtime
  settings. Check conversation continuity against a clean replay.
- **Two skills.** Qualify each alone. In both installation orders, test
  each skill again. Require a new request that needs both in one answer, with
  no solved joint example. Remove either and compare the survivor with
  a clean installation.
- **Twenty skills.** Interleave the jobs in live conversations under the
  [Rung 3 criteria](INTENT.md#rung-3-reversible-multi-task-specialization-pareto-tradeoff).
  The long-term target is [1,000 specialties](SPECIALTIES.md) available on
  demand. Catalog entries count only once qualified.

[Nonlinear layer folding](FOLDING.md) asks how operations interact within
a layer, across layers or diagonally across recurrent passes. Examples
include mixing a layer’s own expert buffers and skipping or reusing layers.
For a proposed fold, compare unchanged, weights only, execution only and
both together. Trace what connects, which weights change and when.
