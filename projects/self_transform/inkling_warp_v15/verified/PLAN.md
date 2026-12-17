# Can the assistant check several proposed answers while it finishes reading?

**Preserve the strongest reviewer's complete model scores and beat its fastest matched implementation.** The [earlier result](../preview/RESULT.md) favored ordinary cached examples, so use them. Treat the [program](receipts/task/review.json) as data specifying how to ask and verify four questions. It occupies 6,758 bytes, including a model hash and checksum. Its contents are text tokens and grammar. This does not test storing a new linguistic skill in weights.

## The specific change

Code can propose a sequence of answers faster than the model can generate them. A bad guess only spoils subsequent predictions. For example, when estimating whether the draft addresses the question, the model has seen a proposed answer on factual support. If the factual answer was wrong, discard that responsiveness estimate even if it looks confident.

Ask Inkling to score each decision position in the same prefill. Keep the prefix up to and including the first disagreement, which is the model's own decision on the correct history. Verify its consequences again before returning any later decision. The code sees only the public fictional record, question and draft. It has no authority to release an answer.

Compare three ways to run the exact same program.

1. **Serial.** The original four decisions using the actual Reploid scheduler and ordinary cached prompting. Verify every full logit row against the previous run.
2. **Linear verification.** Give an ordinary speculative implementation the same cheap application code, packed verifier, arithmetic, partial writes and retry strategy. Let it ask the first question with the draft, then verify the next three in one call. This is a stronger rival than serial generation.
3. **Joined verification.** Issue the speculative tokens with the final portion of the input itself whenever its original matrix multiplications use the small-row kernel. Remainders of 32 or more use the linear path so we do not change the original prompt's arithmetic. Keep every fallback in the total. No new fit or control selection.

Input history is the same 3,000-token thread. Restore that history and charge caching the eight-example role once. A new conversation or changed prefix would require rebuilding that cache. Every draft starts from the same cached role. This is a stream of different review requests. Do not require any user to put examples after an already-read draft. Use the [existing code](../preview/checker.py), independently of the prompt's judgments. Both speculative methods pay its full process and runtime cost on every request. In the earlier data its first three guesses agreed with the model on 36/64 drafts. This motivated testing, and makes this a development comparison.

## What must stay identical

A speculation consists of the final prompt portion if joined, then groups of five, five and four input tokens. Subsequent attempts drop the first committed group. The first group in each call is known. Only its keys, values and causal convolution history advance. Never write a guessed continuation into the retained prefix. When a later segment reads an earlier one in the same call, round keys and values through the same 16-bit storage format used between serial calls. The current segment retains float32. Use the [single-question arithmetic](../branches/WIDTH.md) for all short segments, even if their combined size crosses the kernel threshold. Keep all 48 block visits, exact expert dispatch and full output projection. The query width flag selects a multiplication order only. It does not reset attention positions.

The first prompt's complete history hash and all four full logit hashes must match serial execution, including on a retry. Keep API calls private. Restore the original chat and both earlier fact logits. Require the same checkpoint, audited expert bank, role tokens, per-draft order and provider guard as the original. A failure of any check blocks interpretation. A host failure must be preserved. No new product or scientific claim follows from the technical sequence.

## Decision and costs

Run sequence 1 on three requests first, the first examples in the pinned shuffle with prompt remainders of 32 or more, below 18, and 18–31. This covers the fallback, a small batch and a batch crossing the dispatch threshold. Stop on a mismatch. If all pass, use sequence 0 for the 64 open drafts in 32 pairs. Interleave in a deterministic per-draft shuffle. Source manifest SHA-256 is `d040d28769b44b2b82ce11fbd271ebc95565e00a48167958fb7470683ae74d6c`.

Require at least 5% less measured time for joined verification over **both** other implementations on all 64 complete reviews. Add the common time for starting the pipeline, verifying the file, loading the public thread, preparing the role and final thread repair with both probes to each implementation. Include restoration before requests, proposal, verification, first-history digest, every retry, output readback and scheduler settlement. Report the warm comparison separately, even if it points in a different direction. Log the full trial duration including the additional audits and technical sequence. Track file bytes, shared code, snapshots, host RSS, device allocation, concurrency, token visits and cold expert transfer. No model copy per question or per skill.

This is a necessary engineering screen only. An optimized generic decoding runtime can use any shared improvement. Neither approach gets credit for a novel model capability from an ordinary prompt. A real user claim still needs fresh, independently authored inputs, blinded scoring, repeat hardware, the best matched code, prompt, retrieval and adapter solutions, and total lifecycle costs including preparation. No deployment, use of any sealed reserve, or permission to send a message follows.
