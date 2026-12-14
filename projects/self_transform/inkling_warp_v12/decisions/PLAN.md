# Does the training objective reward choosing the right branch?

## Evidence before this experiment

The original Vale LoRA fit 799/808 teacher-forced tokens. It then produced eight legal solo functions but only three correct ones. Every case passed the entire grid where both readings were present and the grid with both missing. All five failures belong to the one-missing case. Six generations had the same token sequence. These observations come from the first development screen. No confirmation data enter this test. The original method's rejection stays in force.

## A numerical null

For terminated targets with empirical probabilities p(y), a generator that ignores the request but can use all earlier answer tokens minimizes teacher-forced total loss by taking empirical child proportions at each answer prefix. Its negative log likelihood in nats is N H(p), because those proportions telescope to p(y). The sum over all target tokens is divided by the total number of target positions. This is an exact optimum for the request-blind class. It is achievable by a simple trie. The measured loss being at least this large does not itself prove a learner ignores the request.

Build that trie on the solo training targets. Count which conditional choices carry all the entropy. A greedy tie picks the lower token ID. Report its next-token accuracy under teacher forcing, all complete functions, and the best accuracy for a request-blind decision. For the original fitted B adapter and the new one, measure actual teacher-forced losses and hits at split positions and everywhere else, plus ordering between the four possible policies. Evaluate the old teacher only after the new one is frozen. Test whether gains in the exact answers coincide with lower loss on the split positions.

## New control B2

Change the training signal. Keep the starting unedited SVD and gradient, 16 examples, frozen SHA order of pairs, 24 AdamW steps, optimizer settings, three layers, rank, full model, batch size, decoding rule and resources from the first [policy comparison](../workflows/FIT.md). At each step combine the ordinary full-vocabulary mean loss L with a conditional split objective.

* Use a trie constructed entirely from training answers. Let D be the mean cross entropy at the visited branching nodes, restricting candidates at each to its observed children. This asks for the decision separately from the syntax. Average within an example, then over the two examples.
* At the first divergence of two different targets in the minibatch, let i,j name the records and a,b their respective next tokens. Use R = softplus(−((z_i[a]−z_i[b])−(z_j[a]−z_j[b]))), where z denotes the capped vocabulary scores at the common answer prefix following each request. Every request-independent score offset cancels. When the targets are the same set R=D.
* The combined loss is L/2 + D/4 + R/4. This is one alternative training strategy. It cannot isolate the contribution of D from R. Check the added gradient on a small tensor by a separate probability calculation and finite differences. No other rate, restart, validation-selected position or loss sweep. Final weights only.

On the fitting set, distinguish decisions at a common prefix from downstream repetitions that can be predicted by copying that choice. Use the full output distribution to report branch and non-branch NLL. Also report the fraction of all different-target pairs whose first distinct answers are ordered correctly by the two context-dependent logit contrasts. A tie is not a win. A constant linear score offset cannot improve this statistic.

## Decision and downstream rules

Start a separate training comparison on the revised loss only if this teacher reaches at least five of eight native correct functions, gains three or more over both original and translated base, loses no more than one of the original factual successes, and improves by two or more over the 3/8 teacher. For the additional mechanistic claim require lower training branch NLL and a strict improvement in between-target ordering too. The earlier frozen rank-four A stays unchanged. Either outcome requires reporting the repeat against the original B and against the stronger eight-of-eight prompting control. No promotion to a fresh evaluation.

Evaluate B2 alone, B2 on the joint prompt, and both orders of the two adapters on the sixteen combined requests. Compare the same branch tables and factual probes. Retain the original solo A's joint responses for the external fixed-branch control. A joint result below ten, below either solo by fewer than three net gains, or with a new factual loss cannot qualify. Treat both orders as required. No joint supervision or peeking at evaluation labels during fitting. Run the actual resident controller in a single process and verify the opening hashes and complete factual logits after removal.
