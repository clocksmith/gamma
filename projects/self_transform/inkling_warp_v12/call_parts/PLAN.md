# Which part of a call changes with rank?

This analysis is fixed **after the twelve outside scores and four completed fits, before any rank development generation**. It only reads locked, offline scores. It cannot alter the [rank decision](../slot_calls/RANK.md), promote any method, trigger a fit or open the 192 other requests. The question is whether any gain between rank four and rank 32 survives looking past punctuation and the operation name.

## Observable decomposition

Record one row per development request. Require an exact, terminated call from a model to earn credit. For each of the 128 paired calls mark one of four outcomes, rank 32 alone correct, rank four alone correct, both or neither. For a one-sided success, count what was wrong on the other side. First separate an absent stop or an invalid parse. For the remaining legal outputs inspect **all** combinations of three errors, with no precedence between them.

* Wrong action name.
* Wrong ordered sequence of field names. The number of fields matters.
* Wrong ordered sequence of copied values, including count and spelling. If only the field names are swapped and strings are still in their proper positions, this indicator stays clear.

Thus joint errors remain joint. The sum of the gains minus the sum of the losses must equal the primary result. Also count parseable pairs, both actions right and fully correct field names on both sides, in which the **only** remaining disagreement is the values. Show all 32 operation-level deltas and all 14 scenario totals. Drop one scenario at a time to show concentration, without interpreting these sensitivity bounds as confidence intervals. All procedures also report whole calls on the 101 requests with at least one new value string and 27 without, and on one- and multiple-field requests. Derive novelty from the hashes of the 256 fitting answers' values alone. The briefing on field counts and novelty was already known at design time.

## Counterfactual

The best outside generator was features-features-one (38/128). It supplied a legal action for every case and got 101 right. Independently of LoRA rank, how often would that *same* action be right together with the fields already emitted by a given arm? Use the exact intersection of its action indicator and the recipient's complete ordered argument indicator. An invalid or unfinished recipient always fails. Also report the reverse intersection. If the gap reverses, the two arms depend on different coincidences of action and field success. If the gap persists with shared actions, changing only action selection cannot explain all of it.

These are fixed arithmetic intersections. They are not new model generations. The joined strings are not necessarily within the 48-token limit. Running a separate feature extractor incurs time and memory, and a changed first token could change every subsequent token. There is no causal intervention or serving credit attached to these figures. Actual votes and approval still use full free generations. Compare the measured fitting-gradient decomposition [separately](../call_gradients/PLAN.md).
