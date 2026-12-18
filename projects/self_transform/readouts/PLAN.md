North-star link: On unfamiliar jobs, can a better reading of Inkling's three passes identify when consulting another model will improve a complete answer?
Headroom check: Of 240 evaluation requests, each router can consult on 60. A four-answer gain needs at least four more repairs than losses and a reference score of at most 236. Five repairs and one loss would suffice against local alone. Report the actual feasible margin and both clocks on separate teaching jobs before evaluation. No GPU, paid calls or promotion.

# Reading the value of a second opinion

The [regime audit](../consultation/AUDIT.md) closed the familiar routing cases. The old learner never encountered a successful repair. This study uses fresh independently authored jobs, verified feedback for every teaching alternative and full-context access to the final six layers. It tests [G2](../GOALS.md#g2-intervention). Reading the final answer sooner, recognizing an error and benefiting from intervention are separate outcomes.

## Data and boundaries

A fictional local assistant applies a short written policy to one item and returns a single complete Yes or No decision. No action follows. One author creates 40 jobs with 12 items each. A separate judge labels every item without seeing the author's answers. Resolve disputed or ambiguous items before freezing the input and key digests. Preserve the disagreement record. This is a controlled development study, with no claim about natural frequencies, live chat or older reserves.

Use [the fixed order](common.py). Sort job IDs by SHA-256 of the ASCII string `readouts-1/` followed by the ID. The first eight jobs (96 items) fit the readouts and the local calibration. The next twelve (144 items) train routing and adoption. The remaining twenty (240 items) evaluate the frozen methods. Within each job sort item IDs by the same construction. In each of twelve rounds use one item per job, sorting jobs by the same hash with the zero-based round and a slash prepended to each job ID.

Keep labels outside the inference workers. Freeze data and source before comparing methods. Freeze fitted parameters and the projection hashes before running the evaluation jobs. Record requested IDs before reading peer answers, then record adoption decisions before opening the evaluation key. The complete peer panel is collected for scoring, including unselected requests. Charge collection separately. No evaluation labels update a policy. Use the same text for both models in their respective chat formats with an answer prefix and no prior examples. These are new jobs, with no previously prepared job rules to reuse.

## Six readouts and policies

Use the [CPU Inkling implementation](../inkling_cpu_v1/cpu.py) and [vectorized experts](../inkling_warp_v9/fast.c), a single frozen checkpoint, the signed Yes minus No logit gap and the two-choice softmax. Capture the two six-layer block sums after each pass for every token without replacing any activations in the original path. At the first and last request of each split and the first after fitting, require bitwise final-hidden-state agreement with both a replay of the third Coda and the original computation. Stop on a mismatch.

| Arm | Signal used to rank requests |
| --- | --- |
| A | Lower absolute final gap, equivalent to lower binary confidence. |
| B | Disagreement of the three raw pass projections through final normalization and the two vocabulary rows. |
| C | Disagreement of three frozen, pass-specific affine predictions of the final binary gap. |
| D | Disagreement after independently applying the original six-layer Coda to the entire context after pass one and pass two. Reuse the normal answer for pass three. |
| E | Repeat D after translating each of the two loop block sums toward its pass-three mean. |
| F | Learn the expected change in correctness. F0 sees only final output features. FB, FC, FD and FE each add the named readout. FC is primary because it avoids extra Coda runs. |

For B through E use the Jensen-Shannon divergence of the three Bernoulli distributions, in nats. Report each pass's vote agreement with the final model, gap prediction error, truth accuracy, and errors identified at the same review budget. The [Goodfire investigation](https://www.goodfire.com/research/interpreting-inkling-2-mini/) motivates this comparison. C targets only the two-option decision. E is a test of mean alignment, which can also move answer content. It cannot establish the existence or causal role of a pass counter.

Fit C on the first 96 items using a unit-length final-token vector from the last block of each pass. Regress the original final gap on the centered features, with an unpenalized intercept and a ridge penalty of 0.1 on the sum of squared errors. For E, average the difference between each pass-three block and its earlier counterpart over all tokens, then equally over those same 96 prompts. Add each offset to all positions on the corresponding branch only. Neither method sees the helper or the answer key.

The helper is the existing Qwen3.6 35B A3B Q4_0 checkpoint with one CPU slot, no prompt reuse and a private Unix socket. Use the largest conditional probability of the two answer tokens. Add the same offset to both logits before requesting the top two probabilities and verify both token IDs. Practice must match an independent unshifted ratio within 0.00001. Every request is advisory. Never contact an external service.

## Consultation and adoption

Keep the original local answer unless a policy explicitly switches it. As an additional local rival, fit a linear calibration of the bounded signed score to the verified signed decision using the first 96 items. In all fits below the intercept is unpenalized and the ridge penalty is 2 on the sum of squared errors. Standardize columns by their training means and population standard deviations, with a floor of 0.001.

For F0 use the signed binary expectation (twice the Yes probability minus one), its absolute value and the local vote encoded as -1 or +1. For the other four predictors add the three corresponding signed expectations oriented toward the local vote, and their divergence. Fit to the change in correctness from adopting Qwen (+1, 0 or -1) on all 144 training items. For adoption, train only on disagreements, adding Qwen's absolute signed expectation. Decline a switch at zero or below. Keep agreement as an accepted unchanged answer. With no training disagreements, decline every switch.

In each evaluation round select the five highest priorities for each method, breaking ties by ascending request ID. Show always accepting and learned adoption on every selected list. For A through E use the matching F gate, using F0 for A. Compare all adoption rules on A's identical list as well. Report a separate optional policy for each F that skips nonpositive requests within its five. All simulated calls count, including rejected replies. The peer comparison also includes calling Qwen on the entire panel. Stop and report a technical failure if any recorded pair is incomplete.

## Decision and accounting

The primary FC policy with learned adoption must beat each of raw and calibrated local answers, A with either adoption rule and F0 with learned adoption by at least four complete requests. Each lead must stay positive after omitting any one job. Report the other arms even if the primary screen fails. For every comparison show actual changes in both directions. A different secondary winner earns a new independent test only. Do not optimize another method on these labels.

Even a successful accuracy screen does not establish G2. Compare the strongest simple rival with all costs charged. Measure CPU forward time, branch time, training, context preparation, consultation, input tokens and bytes, peak process memory, retained state and verification. Include initial collection and the cost of the 240 evaluation calls in the research ledger. Describe the costs of each prospective policy by summing its recorded components, separately from the actual runs. The models run sequentially, so these sums cannot certify a combined service, network latency or a latency advantage. Keep all records reproducible without publishing model weights or raw hidden states. Require a separate grader to reconstruct selected requests and outcomes.
