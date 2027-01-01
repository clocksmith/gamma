# The complete AntiLoop merge loses only 430 bytes of information with the adapter present

**Quarter turns restored all 622,854,144 starting binary16 words and all compiled BF16 factors. Simple reordering did the same.** Both retained the entire 34,996,224-byte adapter. Relative to packing the inverse separately, the saving in additional recovery storage is 430 bytes. There is no evidence that turns improved the model's answers or reduced total cost meaningfully.

We loaded every attention matrix touched by the real [AntiLoop rank-32 release](https://huggingface.co/Chris0105/Inkling-2-Mini-AntiLoop-LoRA/tree/a530cd43104fd80b6759d48cd582a4430c3810ee) on Inkling 2 Mini. For each merge the reference was one binary16 rounding after adding the rank products accumulated in publication order in binary64 to the converted checkpoint. The 120 active projection digests matched that reference. Only the numerical projections were exercised, with no inference in this run. The starting alphabet is the 8,704 finite binary16 words obtainable by conversion from BF16. The result does not cover arbitrary binary16 starts or recover the discarded BF16 source values.

## Where did the 430 bytes go?

Ordinary subtraction missed 1,699,649 starting words. Snapping to an eligible start still missed 1,734. Only 3,414 words had more than one compatible source for the given adapter. The product of their possible counts takes 3,440 bits to index in the worst case. That small index is enough because the inverse knows the weight grid, the whole active matrix, the complete adapter and the rounding convention.

A quarter turn on the same two coordinates of each factor preserves its contribution to the low-rank product. We first put the factors into a reproducible canonical order. We then encode the origin index in the signs and permutation of the common rank axes. No saved copy of the input projections or retained correction stream is needed. We give up the publisher's original factor ordering. The [count and upper bound](PROOF.doc.jsonl) concern universal finite linear rank changes. An adapter-specific choice of allowed exponents is a different class.

The [worst single matrix](TABLES.doc.jsonl) needs 180 bits. Its own rank-32 planes cannot carry that much information. With one index per matrix, quarter turns would cover 119 sites and permutations 116. With a shared index for all 120 matrices, even fixed disjoint planes have sufficient capacity. The installed adapter therefore cannot be treated as 120 independently reversible files.

## What the numerical check cost

Using one CPU thread, quarter turns took 47.25 s to install and 61.10 s to undo. An external index took 49.09 s and 61.07 s. The [measurements](TABLES.doc.jsonl) include preflight, commit and checks. Reciprocal dyadic scaling also succeeded in 47.16 s and 61.03 s, giving up preservation of component magnitudes. These were single passes in fixed order with no speed claim. We also tested products accumulated directly in each active rank order. One sum differed for the permutation arm by 3.39 × 10⁻²¹. All deployed arrays were formed in the declared order and verified against the ordinary reference. Permuting factors is not a general guarantee of bitwise equality under floating-point reduction.

[Prospective criteria](PLAN.doc.jsonl) · [Implementation pins](LOCK.sha256) · [Replay and accounting](REPLAY.doc.jsonl) · [Verdict](verdict.json) · [Next experiment with the factors discarded](../native_joint/PLAN.doc.jsonl)
