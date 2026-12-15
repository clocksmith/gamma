# What would earn Rung 3?

**Show one important tradeoff won against the strongest matched alternative.** The [project standard](../manuscript/RESEARCH_PROMPT.md#let-the-evidence-decide) permits a narrow claim about a specific task and budget. Better quality at matched cost or lower cost at matched quality could qualify. A general specialist claim separately requires four fresh specialist wins over both base representations, correction for multiple comparisons and preserved unrelated skills.

## ST14 remains at Rung 2

* Four examples solved all 16 development requests. No room remains to win on accuracy. The independently authored reserve stays closed.
* Direct fitting gave the 15,944-byte additive baseline 15 native passes. Both the sine and linear lifts solved one. Retire the shared sine program for this task.
* The full specialist solved 15. Removing its 72 query, key and value updates preserved every pass and failure. Those updates alone solved zero. Retire that compression target.
* The active FP32 expansion cost as much as a full BF16 backup of the edited sites. The slowest verified transition took 4,561 ms. Exact recovery alone earns no serving advantage.

See the [frozen rule](PLAN.md) and [results](README.md). Reproducing a score on these inputs cannot change this verdict.

## Proposed quality test, on hold

Can one resident Inkling adopt a change to a real tool's contract while continuing to handle unchanged requests correctly? Use two documented versions of the same interface. Score complete calls against a local simulator. Nothing reaches a live service. Include requests that change answer between versions, requests that stay the same and requests with insufficient information.

1. Give each approach the same specifications, examples and development feedback. Measure what a rule-based converter, retrieval with examples and the best compact additive adapter already solve. Check for a repeatable error that still matters when every method can see the schema. Drop this application if there is no room for the proposed gain.
2. Test one idea. Fit a small correction to what changes between versions. Use pairs of requests that differ in one decisive fact while constraining changes on unaffected pairs. Give ordinary adapters the same pairs, objective and tuning budget. Include the ST14 rank-one method. If an external adapter can apply the same update within budget, it should reproduce the answer. A tie rules out a quality advantage from writing the weights in place. An outside selector cannot support a claim of autonomous editing.
3. Freeze the evaluator, control selection, sample size based on paired development disagreements, independent units, statistical test and resource ceilings before the confirmatory fit. A separate author supplies unseen requests. Run one blinded evaluation only if the candidate clears the development criteria. Publish paired outcomes, costs and a replay, then stop on a miss. Do not substitute a different metric after seeing scores.

The following thresholds are a proposal for a future protocol. They were never ST14 grading rules.

| Deliverable | Pass condition |
|---|---|
| Runnable comparison | One checkpoint, the same available evidence, matched tuning and serving budgets. Include tuned quantized LoRA, VeRA, orthogonal and linear edits, activation steering, prompting, retrieval and the best application-specific code. |
| Independent scorecard | At least 10 percentage points more complete answers than every eligible control. Simultaneous 95% lower bounds for the paired improvements must exceed zero. Group related requests. Report gains and losses by request. |
| Cost and recovery | At most 16,384 specialist bytes. Charge shared bases, peak RAM, search, prompt processing, decoding, switching, checking and undo. Keep all 15 original factual successes and pass a separate fresh retention test. Switch back to the old contract, restore every original weight and probe logit bit, and reproduce the old answers. |
| Independent replay | Pin all code, packets, controls and the grader before the new evaluation. Record any outside trainer or selector. Publish the outcome even on failure. |

Deliver a runnable session that shows the old behavior, the changed behavior, a case where the edit should be declined, and restoration. Include the frozen scorecard, independent replay and complete cost record. Report the best counterexample alongside the headline.

An efficiency claim needs a separate predeclared saving at matched quality. Neither approach requires LoRA to fail a preliminary test.
