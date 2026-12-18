North-star link: Can Inkling skip work when an intermediate read cannot affect consultation, while keeping every decision exact on both phrasings of 240 fresh requests?
Headroom check: On the prior 240 teaching items, the frozen Coda policy made eight repairs and three losses, scoring 190 against confidence 186 and calibrated local 183. Twice that four-answer margin fits below 480. The proposed bound would have skipped 78/480 extra reads costing 84.38 of 524.35 seconds, above a 10% branch target. These are in-sample counts. No GPU, blind reserve or promotion.

# Can Inkling skip a read that cannot change its decision?

Two questions have separate verdicts. Does a **computational shortcut** preserve the full policy and save measured time? Does the **policy** transfer to unfamiliar jobs and beat a simple change in how the question is represented?

The [original study](../readouts/RESULT.md) made FD a secondary comparison. The [answer split](../readouts/RESULT.md#how-much-depended-on-inklings-yes-or-no) prompted this transfer test. We reuse the original fitted arrays and all coefficients without any update. The only work on previous items here is the [teaching-only headroom calculation](TEACHING.json), using the two original groups interleaved one item per job per round. The first eight jobs lack fitted C measurements, so the teaching comparison omits FC. All evaluation cases here are new. This is the second development test of the readout family. If the quality comparison misses, stop that line for a regime audit.

## Requests

An independent author writes 20 different fictional eligibility policies, each with 12 items. A separate judge answers all 240 and checks the complementary wording. Require agreement before freezing. Use the same rule and item with two questions, "Is this item eligible?" and "Is this item ineligible?" The correct answers are complementary. There is no downstream action. This is a development experiment with separate roles on a shared filesystem.

The [fixed sequence](panel.py) hashes item IDs within jobs and job IDs within rounds. Each round contains 20 different jobs. Keep the same item order on both phrasings. Alternate which phrasing goes first by round. Treat each independent question as a complete request. Neither model sees the other question or answer. Also count the 240 pairs on which both phrasings must be correct. Consistency alone can reward two wrong answers.

Freeze cases, source, criteria and the independent scorer before the first comparison. The CPU worker gets only public model parameters or their teaching products and unlabelled inputs. Record the complete selections before collecting any Qwen answers. Then give each policy only its replies before locking adoptions. Grade with the separately held labels after that. Do not change any method based on this test.

## Exact computation

Each FD comparison uses one loaded Inkling. Compute the complete ordinary local answer and then invoke the original six-layer Coda on the pass-two state. The full path runs the Coda on pass one too, for every question. The shortcut holds the first state for each of 20 requests, computes an upper bound on each possible FD score, and opens states in decreasing bound order. Once the remaining bounds fall strictly below the fifth-best exact score, skip their first Coda. Use ascending full ID for ties. Recompute all local prompts for the second method. Alternate full-first and shortcut-first by batch. Each ordering contains both question types equally.

For an unknown first Yes probability p, known second and final probabilities q and r, and m = (p+q+r)/3, the variable part of the score is

    a (2p-1) - b [H(m) - (H(p)+H(q)+H(r))/3]

H is binary entropy in nats, a includes the sign of Inkling's answer and b is positive. The bracket is convex in p. Its second derivative is (1/[p(1-p)] - 1/[3m(1-m)])/3, nonnegative by concavity of x(1-x). Thus any interior tangent of the score is an upper bound over the whole interval, including both endpoints by continuity. Use 24 derivative bisections and maximize that line at the two endpoints. Add 0.0000001 for floating point guard space. This is a real-arithmetic argument. Require the [implementation](bound.py) to verify every bound against the fully evaluated score, including skipped items. Fail on any violation.

Require identical input hashes, token counts, local gaps, tuned projections, second Coda gaps, all obtained first gaps and exact priorities, five selected IDs per batch, adoptions and final answers. Require at least 10% less **measured Coda and ranking time** in aggregate and lower total elapsed batch time in each order group, counting conversion, memory handling and selection. Include the same tiny FC reader on both paths for the other comparisons. Report branch counts, elapsed costs, extra retained tensors and memory. Report shared model verification and startup separately. There is no implied single-request latency reduction. No other path may use the skipped reads to select requests.

## Transfer to new jobs

Apply the policies below to batches of 20 with five calls each. The Qwen peer, word choice, calibrated local rival, C and D readouts, learned priorities and adoption gates are the [originals](../readouts/PLAN.md). Keep an agreement. On disagreements require a strictly positive adoption score. Automatic methods take every reply. Always charge a requested call, including rejected answers.

- Local and calibrated local use zero calls. Qwen alone receives all 480 requests.
- A uses the smallest absolute gap with automatic adoption. N gives priority to a local No and breaks ties by smallest absolute gap, also with automatic adoption. Both break remaining ties by ascending ID.
- F0, FC and FD use learned priorities and adoption from the final output, fitted pass-specific readouts and original Coda respectively. Show automatic adoption separately on the same selected lists.
- Two simple controls always ask the positive version. For a negative question invert the returned vote. Apply this to plain local and to A with automatic adoption. Repeat the positive prompt cost for every request, including negative ones. Use the recorded positive computations to price this deterministic rewrite. Give no caching credit. The explicit wording convention makes this transformation valid only for the paired task.

For a quality win FD must gain at least eight correct answers out of 480 over **each** of the two locals, A, N, F0, FC and both rewrite controls. Every lead must stay positive when removing any job. Require a positive lead over A on each wording. Report disagreements, opposite-direction changes, gains, losses and both-correct pairs. Report standalone Qwen and costs irrespective of the verdict. A correct shortcut for a losing policy cannot earn that policy adoption. Any competence or cost conclusion stays limited to these jobs. Code implementing each business rule, LoRA, user-level independence, external network costs and real chat remain outside this test.

## Accounting

Use the pinned six-thread CPU setup and private helper socket. Pay for every local forward, branch, repeated run, training dependency, actual helper call, bytes disclosed, verification, scoring and rejection. All 480 helper answers are collected to grade alternatives after the selection lock. No partial panels. Distinguish service component sums from actual physical study time. Verify all recorded selections and scores independently. No method gets new feedback, production authority or access to old reserves.
