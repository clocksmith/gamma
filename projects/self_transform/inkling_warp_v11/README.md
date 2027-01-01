# Does a new rule require a new ordering?

When two cases have opposite answers, an increasing recalibration can move the cutoff between them only if the scores are already in the right order. V11 asks whether a pretrained model ranks new policy decisions badly enough to test a corrective edit. It also rechecks whether the previous adapters actually fitted their training examples.

[Gate and stopping rule](PLAN.doc.jsonl) · [Development results](TABLES.doc.jsonl) · [Factual control](facts/TABLES.doc.jsonl) · [Exact additive bounds](geometry/README.md) · [Replication](REPLAY.doc.jsonl) · [Working manuscript](../manuscript/working.pdf)

## Where v10 stopped

We [rescored](archive/summary.json) the three saved rank-four adapters on the eight examples each had seen. The logged losses preceded the final Adam update. The three sites update on the first step even though one factor has zero gradient. The other factor has a nonzero gradient at every site, so the starting state is not stationary.

| Task | Loss before step three | Loss after | Correct / 8 | Ordered pairs / 4 |
|---|---:|---:|---:|---:|
| Intake | 0.905 | 0.691 | 4 | 4 |
| Appeal | 1.915 | 1.405 | 4 | 0 |
| Release | 0.988 | 0.778 | 4 | 3 |

Only intake ended below log 2. In each task, four rules triggered by validation records never determined any training answer. The adapters failed to fit even before asking whether they transferred. This does not establish what additional steps or more rule coverage would do.

## Rules and contrasts

A case now consists of a natural-language report. One change within a pair reverses the correct response. The fitting and validation scenarios use different settings. Each task has 24 fitting pairs and 16 validation pairs. Full [prompts](make.py) and [narratives](prose) are available. Cell annotations, pair numbers and keys are absent from model input. The four tasks are disagreement between two judgments, exactly two of four adverse outcomes, successive overrides of permission and the parity of effective amendments.

The initial [protocol and scorer](https://github.com/clocksmith/gamma/tree/26e0bf29c270f67c9c16c46ca7306c2aa1f6c789/projects/self_transform/inkling_warp_v11) were frozen before any v11 decision run. The model reads the English instructions. Nonmonotonicity in the counted events cannot force the ordering of Inkling's logits. Even simple additive rules on the underlying facts have different [verified ceilings](geometry/results.json). The permission rule is exactly linear on three cumulative indicators.

For each pair let p be the YES margin on its positive case and n the margin on its negative case. Predict YES when the margin exceeds t. A complete pair requires n ≤ t < p. We count the greatest overlap of those intervals. An increasing transformation of the original margin followed by a cutoff cannot beat that count. A decreasing rule may reverse the order and must be checked separately. The bound says nothing about arbitrary nonlinear postprocessing, new features or additional inference. Oracle thresholds are descriptive only.

## Two tasks survive, two retire the panel

Both unprompted representations got 76/128 decisions right, ordered 38/64 pairs and completed 15/64. They agreed on every decision and ordering. The offset completed 25 pairs, four examples 26 and eight examples 39. These are different comparison budgets. The four-task gate failed for two different reasons.

* **Disagreement** met the two raw limits, with 10 pairs ordered and an increasing ceiling of seven. Four demonstrations already ordered all 16 but completed five. Eight still ordered 16 and completed 14. Even in the four-shot arm a hindsight cutoff could complete 15. The increase from four to eight examples did not require any new within-pair orderings.
* **Exactly two** qualified. Q16 ordered six pairs, and adjustment dropped the complete count from three to one. Eight demonstrations ordered 12 but completed only five. Even their best single increasing threshold could complete only six.
* **Permission** failed both raw limits. The base already ordered every pair. A fitted intercept using the known positive count recovered all 16 complete pairs. So did eight examples. Even the bag of character and word features ordered every pair. Requiring overrides was insufficient to force a new separation.
* **Amendment parity** qualified. Q16 predicted YES on every record. It nevertheless ordered six pairs. The offset completed three pairs and either demonstration count completed four. The paired text classifier completed six.

[Every contrast](CASES.doc.jsonl) includes the paired texts and margins. The [independent verdict](verdict.json) was identical on Jupiter and the Mac. The text comparator was scored separately from enrollment. Its 256 predictions were validated as their own arms after the report writer initially sent them to a scorer that intentionally accepts only the four main arms. The frozen scorer, data and gates are unchanged.

No task was dropped to rescue the experiment. We verified that the conditional trainer refuses this panel. The 25-step Inkling fit, compact coupling optimization, retention and rollback trials, GPU switches and blind confirmation did not run. All 216 separately authored inputs remain with their author. The two promising tasks are exploratory leads only.

## Ask for facts, then apply the policy

A [separate control](facts/PLAN.doc.jsonl) asked the same unedited Q16 model for each of the relevant facts, then combined its binary predictions in code. The [frozen scorer](judge_facts.py) credited a gain of at least three complete pairs in two of four tasks. Disagreement rose from five to eight and exactly two from three to nine. Across all policies it returned 85/128 correct decisions and 27/64 complete pairs. Eight demonstrations still gave 102/128 and 39/64. The strongest method varies by policy.

The control used 416 questions and about 561 seconds of CPU evaluation against 128 direct questions and 113 seconds for Q16. It ordered 15/16 exactly-two pairs, up from six. It got all 64 injury and service questions right, while record loss and physical damage supplied the eight factual errors. On amendments it got all four facts right in only four of 32 cases. Ten of its 14 correct final answers had a wrong intermediate fact. Scoring only the final decision would conceal most of that failure.

The additional result identifies a potentially useful external control for an editor to beat. It cannot qualify the original panel. All counts come from development data. See [factual predictions and costs](facts/TABLES.doc.jsonl) and the [cache and gradient test](recurrent/README.md).
