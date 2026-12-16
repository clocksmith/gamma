# Can a conventional extractor use the same resident features?

**The largest error source in our [first outside control](DESKS-RESULT.md) was an incorrect argument even with the right action.** Give the next control field supervision from all six desks and the frozen state at every input word boundary. Keep the [same requests and domain information](DESKS.md). Correct values must be copied from the input, so recovering a precise sequence of spans can avoid autoregressive decoding.

## Scope

Use only the [existing feature capture](../inkling_warp_v12/slot_calls/capture_calls.py) made on the open 256 fitting and 128 development requests. Verify the exact input digest, capture from the [original logs](../inkling_warp_v12/slot_calls/outside/features.json), both halves of the numerical file and every batch hash. The input prompts in this capture have the original request and format instruction. Use the domain at action selection. Do not give a model any completed development call. Nothing executes a call. No new checkpoint, no new model run and no reserve data.

Before scoring, count the cases for which all needed field **names** occur in that desk's six fitting rows per action. We already observed 117/128, falling to 103 with an action-specific mask. Requiring a previously seen full ordered field sequence within the desk yields 85. Pooling field vocabulary coverage across desks gives 125. These are limits on particular **restricted** decoders. The new extractor can mix fields across domains and propose new orders.

## Frozen ordinary alternatives

Compare kernel ridge readouts on words alone, causal hidden states alone, context around word boundaries and their combination. Use the final prompt state to score actions and final subtoken of each word for tags. The context arm uses the mean word state too for actions. It adds the preceding and following word states and the differences with the center for tags. At the edges reuse the first state or the prompt endpoint. All features precede the answer. Mean-center hidden features by training columns and normalize every row. Use inner products. Combine contextual and text kernels with equal weight, then mix 65% linear and 35% elementwise squared similarity for the joint arm. Use a fixed 0.25 diagonal penalty in all solves.

Use the supplied domain to restrict the predicted operation. Copy one to four spans in order. For scores use eight times the predicted tag indicators. Compare plain path scores, half-weight log transition frequency, that score plus a log field prior for the predicted action, and the prior alone. Add 0.2 to every count in these conditional tables. Discount the global field prior when using an action. These are soft costs. Require a matching start before a continuation. Check the path implementation against exhaustive enumeration up to length five before the real comparison.

Give each of the four methods all four scoring rules and either the 192 training rows or the 256 training and validation rows. Record every complete result. Compare the strongest single setting in hindsight for the entire panel. Reuse the 116/128 headroom stop of [the main comparison](CATALOG.md). A relative ordering here is exploratory. Charge 30,265,344 bytes of training and development features, the [original capture time](../inkling_warp_v12/slot_calls/OUTSIDE.md), text vocabulary, preprocessing, solver, transition state and model execution separately from the dual coefficients. No deployability or cost advantage is claimed.

Check FIELDS.sha256. On Mars with one BLAS thread run python3 -B field_kernel.py ARGUMENT_DIRECTORY FOLDER_WITH_FEATURES twice in fresh processes, at most five minutes each. Require equal output. Save only receipts/field.json and run python3 -B field_report.py.
