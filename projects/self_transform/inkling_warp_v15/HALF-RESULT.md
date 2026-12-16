# The more reproducible changes could not carry the skill alone

**Using both receiving visits solved 15/16. Using either alone solved 0/16, even after matching the full table's squared norm.** Every single-visit condition retained the 15 original factual answers. None returned a single parsable Hemlock function. Retire the 1,604-byte export. The first-order stop prevented eight further generations over the panel.

[Prediction before the third fit](HALF.md) · [Table and repeatability](HALF-TABLE.md) · [Four interventions](receipts/half01.jsonl) · [Joint result](BLEND-RESULT.md) · [Original replications](ORDERS-RESULT.md)

## Where the prediction held

Compare the *same physical layers* in their second and third visits, averaging row cosines within each visit. The first two orders suggested that the later changes agreed more closely across fits. Against the third order, agreement increased by 0.133 and 0.156 respectively, both above the predicted 0.06. Only the order was new. The examples were already known.

## Where it broke

For the first fit we kept 12 of 24 offset rows, with a gain of 1.5 or with the total squared offset norm restored by gains of 2.324 and 1.964. Neither setting rescued even one valid function. Including a translator recovered six and nine with the earlier half and zero with the later half. Those translations receive no native credit. The large late-only edit moved the factual logits by RMS 2.511, more than the joint intervention's 2.240, so a small global change in logits does not explain every failure.

The two **jointly trained** parts made complementary contributions on this task. This does not show that separately learned skills compose. A different single-visit fit was never attempted. The timing dependency also differs from [attention](VISITS-RESULT.md), where the middle intervention could be omitted. The network evaluated every block in all these conditions.

All detached probe and weight digests matched the original. The four interventions took 700.31 seconds on one CPU process with a 21,385,316 KiB peak. Verify HALF-RESULT.sha256 and run python3 -B half_report.py half01. The Mars grader used the original open functions only.
