North-star link: Can feedback from each of 20 jobs teach resident Inkling when to replace its own decisions with local rules on later requests?
Headroom check: The fixed warning flags 55 of 160. Perfect local selection reaches 146 with whole answers or 149 with individual decisions. The existing 141 leaves eight net repairs possible. A score of 143 needs two and remains below 149. No GPU work.

# When should Inkling use a local rule?

This is an open development replay of [v16](../inkling_warp_v16/ledger/RESULT.md) at `01b45c5c71dac6ef18bf5ed07a1cff0670425d53`. The answers, overlap counts and previous threshold sweep are already public. Freeze the comparison before scoring the new policies. No threshold search, new inference, mesh requests, blind cases, production changes or promotion.

## Information available

Use the [resident recording](../inkling_warp_v16/resident/RESULT.md) in its original order. Exclude repeats. Each job has 16 feedback turns followed by eight requests without updates. Both binary decisions must match. Keep the original first answer in the model context when scoring the second. We select between recorded recommendations after both are available.

Use only Inkling's two score pairs, its earlier confirmed answers on the same job, its recorded small reader scores and the [ordinary rules](../inkling_warp_v16/RULES-RESULT.md). The rule author fitted all 320 teaching examples perfectly. Treating those rule outcomes as independent training labels would leak the answers. Learn support for Inkling's choices from earlier Inkling predictions and feedback alone. On a disputed binary decision exactly one source is right. No later label, second model answer, case identity or batch rank enters the choice. Job identity indexes only its own feedback.

## Fixed comparisons

Keep the [existing warning](../inkling_warp_v16/options/PLAN.md) for every selector. Multiply the two chosen binary probabilities and flag values strictly below 0.90. Leave all other requests alone. Compare unconditional Inkling, unconditional rules and replacing both answers on every warning. For each of the following selectors, replace a disputed decision when support for Inkling is strictly below `tanh(1.5 / 3)`. Also score the whole-answer version, which takes both rule answers if any disputed decision would switch.

- **Margin.** Use `tanh(abs(yes - no) / 3)`. This reproduces the [first historical maximum](../inkling_warp_v16/consult/FALLBACK.md) at gap 1.5. Verify the 160 answers, not just the total. It was selected retrospectively.
- **Calibrated.** Recompute the [confidence-only reader](../inkling_warp_v16/memory.mjs) from the 16 examples per job and question. Its prior is `tanh((yes - no) / 3)`. Fit residuals of signed labels with intercept and prior as features and ridge penalty 2 on both. Multiply the resulting score by the sign of Inkling's original vote. These are support scores, not calibrated probabilities.
- **Internal states (primary).** Apply the same sign and threshold to the resident small reader's stored scores. This reader adds a 448-coordinate sketch of six recorded vectors to the calibration model. The archive omits raw vectors and individual pass logits. This tests the existing learned readout only. Direct recurrent disagreement requires a separate recording.

## Decision and accounting

The primary comparison is per decision. Advance the internal selector to a fresh test only if it beats both the margin and calibration selectors by at least two complete requests and stays ahead of each after dropping any one job. This is a pilot screen, not a significance test. Otherwise keep the simpler comparator and stop here. Report each policy's complete score, repairs, regressions, changed requests, job differences and comparisons on identical inputs. Verify that isolating each job reproduces its choices.

Only after saving predictions, grade against the reconciled open labels and compute hindsight bounds with the 105 unflagged answers fixed. Compare whole pairs and individual choices. Include the already recorded Qwen answers solely in the bounds. Distinguish opportunities beyond a particular selector from opportunities unavailable to any local choice.

Report rule preparation, original recording time, state size and host replay work separately. Do not infer live latency, a cost win, safe automation, cross-job learning or a change in rung. Preserve source and input hashes, deterministic predictions, per-request grades, tests and replay instructions.
