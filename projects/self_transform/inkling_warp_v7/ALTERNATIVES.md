# Supplemental development controls

Lock while the weight run is in progress. No change to the frozen
primary gate, no family selection from the results. These are comparisons
on known development cases. Do not use them to claim superiority.

* Use the same eight labels for fitting, same two polarities selected
  by support logistic loss, 16 evaluation decisions, four retention
  controls and identical native YES/NO scorer. Keep the policy explicit.
  Activation transformations operate at the sigmoid-gated input to layer
  23 on the same 32 adjacent pairs. Each gets its own common step size
  by matching 50 percent relative input movement, pooled over the eight
  fit keys. Report separately because this is a different unit from
  weight displacement. Linear lifts are proportional, nonlinear lifts
  use sine and centered cosine scaled by pooled input RMS.
* A scrambled weight control retains the nonlinear curve and readout
  signs, randomizes pair positions and signs using a fixed seed, and
  re-matches weight displacement. Its runtime and inverse use the
  same kernel.
* Rank-one resident adapter. Learn the input factor by averaging
  within-pair unit differences from the eight examples, project out
  the common key and normalize. Use the same signed readout output
  direction as the weight programs. Match the Frobenius distance of
  half the selected base norm. Generate a PEFT adapter for layer 23,
  load and execute through native Doppler. This is a closed-form
  support fit, not full-gradient training. Charge serialized factors.
* Retrieval. Retrieve two complete demonstration pairs by nearest
  filing weekday on a seven-day cycle with index tie breaks. Use four
  examples inside the context. This diagnostic uses fresh prefills.
  No cache-latency conclusions. Do not score retrieval on its own
  training examples. Retention stays under its own system instruction.
  Separately report any runtime incompatibility.
* No method here is competitive with an exact weekday parser. No
  online strategy learning or sealed trial on this benchmark.
