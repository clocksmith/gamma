North-star link: Can a single owner use feedback from 20 changing jobs to teach a common way of correcting Inkling, then remove any contribution exactly without training or keeping another model?
Headroom check: Each job has only 16 earlier examples per question. Shared learning can draw on as many as 320. Small private corrections got 132/160 later requests, keeping every demonstration got 128, and an exploratory threshold using hand-written code reached 141. A useful improvement of eight over 141 would give 149, still 11 below perfection.

# Can one job teach another?

**The test is whether feedback from other jobs helps a new decision at the same job file size.** One owner may opt in to a common learner across selected jobs. This is development replay on [the observed responses](../resident/RESULT.md). No raw model states, real user information, blind questions, or new model calls are needed for scoring a recorded vote.

## Regime audit before changing the learner

* Previous readers cost from 544 to 254,496 bytes per job. With all demonstrations, small, medium and large reached 132, 131 and 130 requests. The signal for more storage is weak. [Isolation](../notes/ISOLATED.md) and [shortening](../notes/SHORT.md) did not raise 128. Keep all the demonstrations, the exact small projection and the observed histories. Stop changing widths and examples.
* Twenty different local jobs expose many more earlier decisions than any one reader uses. Feedback can convey which score patterns tend to be untrustworthy. Different goals can also reverse the sign of a useful correction. Measure those costs, in particular the harm from coupling jobs. The profile covers only these related binary decision tasks.
* This method can change decisions in one job following feedback on another. It has no place on mutually private profiles. Sharing excludes the unchanged chat. Values affect only a supplementary recommendation. They never alter the next query, the other output channel or the checkpoint.

## Fixed test

Use the chronology, feedback and six sampled states from the existing expert-resident stream. Each new query goes through the original deterministic 448-coordinate projection before the correction is revealed. Require byte-for-byte reconstruction of every active file, an identical vote to the original isolated reader and agreement on its score within 0.000001. Keep the same numeric solver penalty, prior, and target.

For each of the two questions separately normalize the original vectors, subtract each job's own past mean and divide by its root mean centered squared length with the original variance floor of 0.015. Unseen jobs have zero state feature until the first stored example. Augment with the constant and the original prior. Use ridge regression with penalty two in sample space on the residual of the signed answer minus the prior. In the main method multiply each inner product by one within a job and one half across jobs. That is exactly a common linear reader and private readers with equal prior variance. The within-job covariance is unchanged. Keep original model decisions as the prefix for question two.

Run together with the private, completely shared and half-shared confidence-only controls. In the confidence-only control remove just the centered activation features. Each arm makes both decisions before receiving the feedback, including on the first 320 trials. No label from the last 160 can enter adaptation. Perform an independent implementation check on all late outputs using a linear system in a different order. Drop each job's contribution in turn and reconstruct without it. Measure how many surviving decisions change, and require exact recovery after reinsertion in original order. Disable each question without any change to the other. This checks the correction layer and its inputs. It cannot retract an answer that has already entered a conversation.

Freeze code before grading. Keep the input digests, prediction file, independent checker, wall time, transient working storage, and per-job outcomes. Count the full physical source run including activation capture. Extra correction and verification costs come from host replay. No hardware timing win can come from substituting replay for a live deployment.

## Decision

Report before-feedback and later scores and pair gains with losses. Compare against the original local reader, ordinary code, its retrospective confidence combination, full history, retrieval and [larger model](../giant/RESULT.md). If the shared method adds no complete later requests over the private reader or costs successes over the full stream, reject cross-job learning in this form. Improvement would justify testing, not shipping. Do not change the sharing factor, normalization, projection or penalty using these outcomes. Further claims require fresh independent examples and physical replay including matched adapter controls.
