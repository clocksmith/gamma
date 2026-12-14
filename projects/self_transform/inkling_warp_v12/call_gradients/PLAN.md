# Are the first four gradient directions just syntax?

Predeclare the follow-up **before the first held-out generation**. The initial full fitting gradient is already public knowledge within the study. Its leading four singular components contain 89%, 91% and 99% of energy at three sites. The first fit has finished. Rank 32 is still training. No change to the [six-rank gate](../slot_calls/RANK.md) is allowed. Wait for every complete development generation and its score before starting this follow-up. No new training, search or reserve use. No new complex code.

### Hypotheses

1. Do the shared separators and termination account for most of the initial gradient in the leading four-dimensional matrix approximation?
2. Once rank four has been fitted, is the remaining dense gradient substantially flatter?
3. How does fitting loss separate by token role? In particular, did any extra fit concentrate on names and values, or on the common delimiters?

These are different questions. A gain in fitting likelihood need not yield any new exact decisions. The diagnostic cannot reverse an unfavorable call verdict.

### Definitions

Use all 256 fitting examples with the exact same causal prefixes, stop, full vocabulary, order, 32 batches and normalization as the original step-zero gradient. Run frozen base, unmerged step-96 rank four and unmerged step-96 rank 32. Load only their supervised fitting records and frozen outputs needed for parity checks. Do not read the 128 development answers or the 192 separate reserve requests.

Assign tokenizer spans from the target string, verifying exact token identities, coverage of every byte and a single stop. Split into action name, field name, copied value, punctuation (only vertical bar and equals signs in their actual delimiter positions), mixed tokens crossing role boundaries, and stop. Every token gets exactly one role. Count every mixed token as content. Never attribute an operation's first subtoken to formatting just because most requests share a prompt. Define a common-syntax subset of only pure delimiters and stop. This definition could miss shared conventions embodied by the names. It does not purport to identify every feature of syntax learned by the model.

For each site compute the ordinary dense gradient G, summing across visits, and another backward pass S from that syntax subset only. Scale both by **all 3,611 target positions**. Let C = G − S and compare to a third backward pass on content in the first batch. Verify the gradient sum across visits there too. Compare the base gradient spectrum and fit-time diagnostics to their frozen values. If the gradient sum differs by more than 0.01% relative norm or the leading fractions fail to reproduce to within 0.0001, reject the computation.

Let P be the top-four truncated SVD of G. Report signed contributions ⟨S,P⟩ / ‖P‖² and ⟨C,P⟩ / ‖P‖². They sum to one. They are **not** fractions of energy and can lie outside [0,1] when components oppose. Report both norms, cosine, the top-four and top-32 fractions of squared singular values of G, S and C, and participation ratios. Use the three gradient blocks jointly by summing numerators and denominators, truncating within each block. Top-four syntax dominance means a joint signed share above half, with at least two sites above half. Substantial flattening means the leading four energy fraction of G falls by at least 0.15 jointly and at two or more sites after the rank-four fit. Record every site regardless of outcome. The rank-32 data are a further description. These are mechanical thresholds on fixed fitting data. No inferential test or method superiority follows.
