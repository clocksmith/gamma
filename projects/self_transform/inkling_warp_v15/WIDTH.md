# Keep the 48 transitions and vary the number of experts

**Does it help to spend computation on different experts at different visits to the same weights?** Dropping an entire visit removed most correct answers. A less disruptive option is to keep every transition and allocate a fixed number of expert evaluations among them. This experiment tests answer quality before spending time on new GPU kernels.

## One program and one fixed budget

Use the [first independently trained attention specialist](SMALLFIT.md), SHA-256 5c8c0ffad2126ab50859d0e3be44638e42784cbef8c967512666d34b549f9707. Require a full-width replay of its factual logits. Each of the 48 visits usually chooses eight experts. Use four, six or eight. Keep their original order and renormalize their unbiased probabilities to the original total of eight. The intervention applies to every token including the factual questions. Detach both operations and discard the private history to restore. The 48 width bytes, eight-byte header and checksum add 88 B to 12,360 B. All variants must spend exactly 288 of 384 logical expert evaluations per position. The 36 recurrent visits, eight outer four-bit layers and four outer eight-bit layers each lose exactly one quarter. That controls both arithmetic and the nominal size of rows read per decoded position. It does not equate actual transfer on a cache hit, or the number of distinct experts touched in a prompt batch.

## Derive costs before seeing development outcomes

Use the sixteen ordinary training pairs under the full attention edit in eight original-order pairs. For a visited input, let y be the eight-expert mixture and y(k) the narrower one. Consider a local perturbation y + a(k) · [y(k) − y]. The new coefficients start at zero, one per visited token and width. Keep the actual discrete expert decisions. Use a single backward traversal per pair, differentiating the full answer cross entropy through the remaining computations. Ignore changes to discrete choices in this derivative. Sum the absolute derivatives across input positions, then average the eight pair costs for each visit and width. These are estimates, since an actual change can alter subsequent expert choices. Verify the vocabulary derivative with autodiff. Do not fit new weights, tune the budget or select by factual answers.

| Arm | Width allocation |
|---|---|
| fixed | Six experts selected as usual everywhere |
| unbiased | From the usual eight, keep the six with greatest unbiased probabilities in original order |
| mass | Minimize the mean omitted weight fraction |
| error | Minimize the squared change divided by full mixture energy per batch |
| shared | Minimize the derivative estimate with equal width on all visits to each physical layer |
| visit | Minimize the derivative estimate independently for each visit |
| rotate | Move visit one's widths to visit three, two to one and three to two |

Use [exact discrete optimization](width_plan.py) on each cost table under each group budget. Prefer the lexicographically smaller widths on ties. Duplicate schedules reuse one result. No arm learns from development.

## Decision

First check preservation of all 15 original factual answers out of 16. Skip code generation on a failure. Generate all 16 ordinary development functions for surviving schedules and check full restoration and every control digest. Strict success requires retaining **all 16** correct functions and all original facts. If visit fails, retire this 25% derivative schedule. If fixed, unbiased or shared reaches the same joint outcome, prefer the cheaper simpler rule and drop the need for visit-specific adaptation here. Require visit to gain two native functions over each surviving alternative before crediting timing. A factual failure in a rival does not establish a two-function advantage. No selection of a new winner for an accuracy claim.

On CPU the packed implementation always **evaluates all eight** and then applies the narrower mixture. A successful mask needs separate physical execution that omits expert work, real time and energy evidence, broader tasks, and controls including dynamic per-token widths, expert caching, conventional pruning, ordinary specialists and warm prompting. A schedule available to everyone is a general serving optimization. Calling it self-editing would not establish an advantage.

Check WIDTH.sha256 and its dependencies. Use the pinned CPU environment and Mars grading separation, no reserve. Run `python3 -Bu width.py NEW_DIRECTORY` with six threads, 52 GiB peak and 45 minutes. Grade only emitted programs. Recount with `python3 -B width_report.py width01`. Report the time spent on calibration and the observed scope of restoration.
