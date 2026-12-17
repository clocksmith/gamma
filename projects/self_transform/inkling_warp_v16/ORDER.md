# What the learner can see

**A new job arrives every turn. The learner must commit both decisions before receiving any correction for that turn.** The independent author froze the [twenty jobs and forty questions](jobs.json) first. The [chronology](chronology.py) and assignment are fixed without looking at item texts, policies or labels.

One round presents all twenty jobs in a new deterministic shuffle. No two neighboring requests share a job. Each job has its own independently shuffled item order. Hash the UTF-8 compact JSON representation of ordered triples of zero-based round, job ID and item ID with one trailing newline. The 480-entry SHA-256 is `ad3ef18eec6de43a6d342b98903940fbabf2e402f70c9044ef536097b1c6cf24`.

The first 16 rounds permit feedback after each decision. A confirmation is feedback too. It must be counted separately from correcting a wrong answer. The last eight rounds receive no feedback. No request may use the correcting label for itself or a later request, even to choose a threshold, a demonstration, the representation, a memory allocation or a fallback. Model inputs exclude author IDs, future items and private conventions. An independent judge reads the private conventions and the original items without access to author answers. Resolve any disputes before preparing the input stream. Report any unresolved ambiguity. Do not drop items based on method outputs.

Use one job as the comparison unit when judging transfer across jobs. Report joint accuracy per job, the first decisions, the trajectory with feedback, any regressions, check-level results and after-removal equivalence. These are controlled open examples, not observations of a person's private workflow. The [task contract](TASK.md) and [regime audit](AUDIT.md) define scope.
