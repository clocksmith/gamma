# Do different expert choices carry the compact Hemlock behavior?

A Q/K/V update can change expert choices at later states even when all router weights stay untouched. Measure the indirect path on equal prefixes. The previously trained 15,944-byte specialist supplies only its Q/K/V factors. Use the external dot and accumulation with the original gain values, no router deltas. Use the same 16 development requests, 324-pair grader, factual probes, termination and 96-token cap as the mask study. Keep all reserves closed. No refit or model download.

For every prefill or incremental step, maintain two independent caches on one resident model. First evaluate the unchanged network on the current prefix. Save indices of all eight selected experts and their normalized mixture weights at every visit. Then evaluate the changed reader on that identical prefix. Report ordered and unordered expert differences separately, with the number of selected members replaced. Append the edited reader's greedy choice to **both** streams. If the intervention changes later tokens, regenerate the control on those new prefixes. Comparing outputs of two unrelated continuations would confound cause and effect.

Run three variants.

1. Observe the Q/K/V program's natural routes. Require the original 15 successes, no new failures, and all 15 factual answers as an interpretability gate. Compare text hashes too.
2. Force the original eight expert IDs in original order, but compute and normalize their mixture weights on the edited states.
3. Force both the original IDs and the original normalized mixture weights. The expert inputs and contents still operate on the changed state.

Check that observation alone reproduces uninstrumented Q/K/V prefill logits. The original control prefill hashes must match the two original base batches. Check the full checkpoint and factual logits after every condition. Include retention while the intervention is active. Score with original independent code on Mars only after writing predictions. Measure cache and time costs. This is a diagnostic, with two forward paths per step and no claim to serving efficiency.

If forcing IDs preserves all original successes, altered expert membership is unnecessary for those successes under this intervention. Losing at least eight original successes is evidence for strong dependence on expert selection. For intermediate losses report the pairs without declaring a dominant mechanism. If clamping weights causes additional failures, mixture strength matters too. An intervention can force unfamiliar combinations of states and experts. Even losing every case would not show that router edits alone are sufficient, or establish that observed changes caused the original training improvement.
