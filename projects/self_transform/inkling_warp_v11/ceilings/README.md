# When the evidence goes missing before the decision

The same model calls can support very different decisions. On the first narrative panel, code combining binary factual answers completed 27 of 64 opposite-answer pairs. We asked how much better *any* decision rule could do on those exact answers, even if it knew the validation labels. This is a retrospective limit, never a classifier to deploy.

[Numbers](TABLES.doc.jsonl) · [Prior specification of the calculation](PLAN.doc.jsonl) · [Per-task witnesses](bounds.json) · [Original questions](../facts/infer.py)

## A finite bound

A signature is a tuple of two to four yes/no predictions. For each contrast, draw an arrow from the signature on the true NO report to the signature on the true YES report. Preserve repeated arrows. An arrow from a signature to itself can never be ordered correctly using only the signature. After deleting those arrows, choosing a real score is equivalent for this objective to choosing a permutation of signatures. Breaking ties cannot destroy a correct strict ordering. The maximum number of forward arrows, O, follows by selecting the last vertex, adding every arrow into it from the remaining vertices, and solving the smaller problem.

A pair has both answers correct only if its arrow crosses from the predicted NO set to its complement. The maximum C is the largest such directed cut. It is attainable by scoring the chosen sides zero and one and thresholding at one half. Every such pair is ordered, so C ≤ O. For P pairs, L self loops and R complete using the written rule,

    P − R = L + (P − L − O) + (O − C) + (C − R).

Every term is nonnegative. From left to right the losses are indistinguishable pairs, contradictory ordering requirements, loss from requiring a single binary decision on every signature, and the gap of the written rule below the best hindsight classifier. These differences compare separate optima. They do not assign a unique cause to each individual error.

## What this rules out

* The 37 incomplete pairs divide into 25 with identical answers, five more lost to cycles, three to binary classification, and four that a different classifier could recover. No rule on those binary answers can complete more than 31 pairs. On amendments alone, 12 collide, another is lost to a cycle, and only three could ever be completed. On exactly two, code already got nine of the ten possible.
* A fixed alternative retains confidence. For a candidate fact assignment, sum the factual margins for its true bits. Subtract the best sum among NO assignments from the best among YES assignments. This is the [existing scorer](../judge_facts.py), defined before the factual run. It orders 49/64, above the maximum 34 for any scores on binary answers alone. At threshold zero the decisions coincide with the written rule on all 128 records. The best four hindsight cutoffs would complete 39/64. Knowing those cutoffs is different from estimating them without labels.
* The same bound on the second panel rules out a simple shortcut. An additive score of a shared report plus the requested name cancels the report within each pair. The maximum ordering from name, mention position, or both together is eight of 16 per policy. Exceeding this shows sensitivity beyond that additive form. Even an interaction with local wording can do it. No comprehension claim follows.

These restrictions concern a fixed interface. They do not constrain another reader, the original continuous activations, a policy that sees both reports jointly, or an editor that changes the factual answers. The new two-subject screen contributes only the public development cases for its name bound, without any model output.

## Reproduction

Run `bash verify.sh` here. The [solver](solve.py) uses a subset dynamic program for ordering and enumerates Boolean rules on the observed vertices. A [second implementation](check.py) considers subsets of the 16 pairs. It discards any subset too small to refute the witness or containing a self loop. All remaining subsets are checked for cycles and incompatible label requirements. The [tests](test_check.py) cover all 729 three-edge directed multigraphs on three labeled vertices, including loops, and reject incorrect bounds. The proof relies on the public case labels and factual margins. It makes no assumption of statistical independence.
