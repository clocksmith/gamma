# Reversible weight programs on Inkling 2 Mini

Can a model construct, select and combine small weight edits that help on new
requests, then recover its starting weights exactly at a competitive total cost?

Only the [engineering gate](GATE.md) is frozen for execution. The six tests
below are a design for a subsequent independent study. No blind set is open.
Keep this work separate from the matched-state optimizer manuscript.

## What geometry predicts

[Transformer², section 3](https://arxiv.org/html/2501.06252v1) trains
expert vectors by reinforcement learning and adapts singular values in
a fixed basis. For one matrix and its fixed thin SVD, permitted differences
lie in the span of the paired outer products uᵢvᵢᵀ. For a unit rank-one
target baᵀ the unrestricted diagonal projection captures

    sum_i (u_iᵀ b)^2 (v_iᵀ a)^2.

This follows from Frobenius orthonormality. An unmatched pair u₁v₂ᵀ has
zero capture and a matched pair u₁v₁ᵀ has full capture. For independent
isotropic unit vectors in dimensions m and n, the expectation is r/(mn)
for r available pairs. It becomes 1/d for a full rank square d by d matrix.
There is no isotropy assumption on Inkling's fitted directions. Integer
rounding can also change the rank of a sum of eight outer products.

IQ03 can couple input keys to output contrasts outside the diagonal span.
This property concerns a single matrix. It implies no ordering of downstream
task accuracy. The [older cubic curve](../inkling_warp_v1/GEOMETRY.md)
only explored two coefficients per matrix. Its 7/48 score cannot stand in
for trained SVF. A direct test would project the *same fitted change* into
the diagonal span and compare it to the full change and a norm-matched
control, with the same site, examples, scale search and evaluation.

[LoraHub](https://arxiv.org/abs/2307.13269) searches compositions of
previously trained adapters. Its [reference code](https://github.com/sail-sg/lorahub/blob/main/lorahub/algorithm.py)
combines state-dict tensors. Mixing both factors can introduce cross terms
BᵢAⱼ, so claiming that every effective update lies in the span of the original
products would overstate the restriction. Measure shared bases, expanded
weights and recipes separately. The earlier seeded Inkling LoRA has a
[32-byte recipe](../inkling_warp_v1/seed_replay.py).

## Six decisions for a future study

| Test | Evidence needed |
| --- | --- |
| 1. Useful edit | One pinned GPU implementation both edits and generates. Report complete exact answers, syntax, content, newly fixed and newly broken IDs, split by family. Compare native FP16 and the quantized base. |
| 2. Reversal | Reconstruct every direction using only the packet, current weights and pinned decoder. Hash codes, scales and serving views at every state. Verify fresh-state outputs. Count all shared state. |
| 3. Breadth | Independently qualify serialization, missing-field abstention and symbolic unit conversion. Require 10–60% base accuracy, at least 14/16 base retention, and a positive adapter control on each development family before sealing. |
| 4. Model direction | Separate base dispatch, library choice, composition and new compilation. Compare the model with fixed routing, a fixed compiler and an oracle dispatcher. Include unnecessary edits and synthesis failures in the denominator. |
| 5. Composition | Test one resident three-skill stack and unseen rule–envelope combinations. Require gains on both constituent decisions and verified removal against standalone hashes. |
| 6. Cost | Match quality and retention against the strongest feasible baseline at each resource limit. Count all construction, prompt, cache, replay, verification, switching and decode costs over identical interleaved requests. |

Before an unseen run, have independent authors and scorers seal disjoint
templates and record generators. Pin sample sizes, the comparison family,
practical effect sizes, equivalence tolerances, multiplicity correction,
compute limits and failure rules. Use paired outcomes by underlying record
and contract. Repeated phrasings do not create independent contracts.
A failed positive control remains in the report. Never replace its test
set or refit on it. The same implementation must meet all claimed conditions.

## Dispatch and constructive compilation

Use only the written specification for the zero-example arm. Have the
unedited model produce four input–target pairs, with no evaluation records,
answers or hidden verifier feedback. Preserve the raw proposals. A public
syntax checker may reject malformed proposals, without repairing them.
A separate supplied-example arm measures the cost of synthesizing support.

Run the four supports through the clean checkpoint. At each target position,
mask out the target ID and record the highest-logit alternative, breaking
ties by token ID. Abstain with step zero when every target is already the
greedy winner. Otherwise let the model choose the site and entry/interior
positions from the support trace. Store the exact choices, contrasts and
coefficients in the packet. Never regenerate competitors from edited logits.
The present JSON-only packet codec must be extended and measured anew for
prose and other contracts. Include checksums, prompt text, token addresses
and any shared conventions. Reject programs over 512 bytes.

Charge selector calls, generated supports, validators, failed candidates and
support scoring. Count one forward evaluation per example even if batched.
Compare against seeded rank-one fitting at identical example and token
budgets, diagonal SVF-style fitting, trained resident LoRA, cached examples,
and unmodified weights. Keep full-budget references separate. Measure
incremental latency against a warmed runtime and cold total latency. One
generation after installation does not make selection or compilation free.

## Meaningful composition and recurrent safety

* For one resident ABC stack, interleave serialization, abstention, unit
  conversion and unrelated requests without per-request swaps. Include
  complete and incomplete records. Score both false refusals and missed
  refusals. Check each item against its specialist alone and the base.
* For unseen combinations, fit rules A₁ and A₂ under plain rendering and
  envelopes B₁ and B₂ on neutral content. Exclude crossed cases from every
  fitting and selection step. Compare A alone, B alone, both and neither.
  Score the correct value, wrapper and joint answer on the same item.
* For layer 17 require stepId 17, passId 0 and readsPriorPass false in
  Doppler. Steps 29 and 41 reuse the edited weights and must never overwrite
  the captured key. [Schedule test](schedule-test.mjs) checks the actual
  compiler. A separate live test must prove key equality and coverage for
  each chunk before using this arm. Layer 23 is execution step 47.
* Apply deepest first against a clean prefix. Undo shallowest first. For
  removal from an overlapping stack, fully clear, restore and replay the
  survivors, then compare to their standalone hashes. Charge the replay.
  Never assume direct out-of-order subtraction works for dependent keys.

## Context and cost

Measure short prompts, a constrained 512-token session and payloads above
1,024 tokens in a larger verified session, with an equal output reserve.
The installed profile specifies 8,192. A 1,024-token local window does
not eliminate the eight global attention applications or indirect paths.
Allow best-fitting demonstrations and consistent prefix reuse. Measure
actual hit rates, truncations and tokens. Include both frequent switches
and long runs between switches. A packet saves demonstration tokens after
installation. Ordinary query KV storage still exists.

The FP16 consumer needs a second 28,311,552-byte Q16 device buffer plus
18,432 bytes of scales for two sites. Changing the pair to three distinct
sites changes these totals. Charge resident factors, temporary key and
hash buffers and per-specialist storage separately. Report measured peak
memory and amortized cost by library size. Treat a fused Q16 matmul as
a different implementation requiring parity and throughput checks.
