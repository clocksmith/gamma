# Did missing names explain the ST13-C call failures?

In the archived ST13-C outputs the larger LoRA gave 14 of 32 correct sequences of argument values but zero complete calls. That observation motivates an intervention. It does not identify the cause. This is a follow-up on the 32 previously graded development calls only. The retired protocol and its result remain unchanged.

## Comparisons fixed before the intervention

Reuse the unchanged checkpoint, original rank-four two-bit fit and original FP32 rank-32 fit. Run each on the same 32 calls under four prompts. Keep the exact original, add the 16 allowed intent names, add the 19 observed slot names, or add both lists separately. Sort lists alphabetically and extract them only from the 64 fitting answers. Supply no pairings, values or demonstrations. One development case has a slot unseen in training. Keep it in the denominator. Use a flat candidate list with no claim of completeness for the slots. The case identifiers themselves reveal the intent. Send only the prompt tokens into Inkling, with anonymous sequence indices. Freeze the same batches of eight and the same 48-token limit across conditions. No constrained decoding or output repair.

Require the active factual logit digest for each fit to match its original ST13-C receipt. Compare the original-condition generations to the archive at the token level. The original batch boundaries differed, so list any changes and compare the new arms to the concurrent rerun in all cases. Use the original exact-string scorer on Mars. Count valid names, correct names, exact ordered argument values, exact suffix and whole calls separately. Include the item-level intersections and gains/losses against original. Higher name accuracy alone cannot count as a solved request. A list supplies both information and additional tokens. This is a prompt comparison and cannot prove the effect of rank.

## Factual losses

Independently of the prompt test, replay the two lost factual choices on each of the five rank-32 sites alone and with each site individually left out. A site that loses a probe alone is sufficient on this checkpoint. Recovery after its omission shows necessity in this particular stack. Neither observation identifies the cause as Frobenius norm, and neither establishes a general safety rule. Do not select another adapter on these probes.

Precompute all deltas and retain a charged 38,928,384-byte FP32 copy of the five originals for the additive replay. Cover all writes by rollback. Verify the complete view of those five sites after every intervention, the base logits between fits and the final model digest. Keep all generated text, task keys and fitted tensors out of version control. No old reserve, new reserve, optimization or new training data enters this diagnostic.
