# Repeated switches on UCI optdigits

CPU toy study, separate from all earlier runs. Freeze after training-only safety controls and before opening the stream schedule. The schedule author and judge operated in separate contexts. Filesystem access is shared. New seeds and schedules reuse one train/test split previously studied. This is not independent evidence about new datasets.

## Matched branches

A 65 by 10 softmax classifier with a bias has one learned log step size per parameter. Use 32 steps on unmodified digits, then copy the classifier, log step sizes and both momentum buffers. Both branches continue updating all four arrays, even across task boundaries. The classifier update uses the current per-coordinate step sizes in both. To update the step sizes themselves, B uses the multipliers learned at the fork and C uses the current multipliers. No other algorithmic difference. The first post-fork edit must match exactly. The hypergradient estimate treats rounding and rescaling as locally transparent.

For each family use 48 independent seed schedules. Each has eight sequential tasks, four different transforms followed by the same four in a different order, with no immediate repeats. Change either image orientation (square symmetries) or the correspondence between digits and class labels (derangements). Every task gets 12 updates. Each update uses two identical-across-arms draws of 128 training examples with replacement, one for training the classifier and one for the step-size update. Per arm per seed that is 96 edits and 24,576 examples after the fork. Score all official test images after every edit. Record original-task loss after each of eight tasks, with no test feedback. No additional optimizer selection.

## Small reversible edits

Store signed integers at resolution 2^-16 for classifier and log step sizes and 2^-26 for momentum. Both arms apply the same kind of integer translation and save its realized signed delta. No wrap is allowed. Refuse any absolute edit over 1/16 on a weight or log step size. Each class's weight change must have L1 norm <= 1/4, which bounds that class's logit displacement for any input in [0,1] including the bias. Check every edit. In reverse order subtract the saved deltas, check every intermediate SHA-256 and compare all final bytes with the fork. This tests reversibility conditional on retaining the deltas. It does not make gradient descent intrinsically bijective or the log compact. RNG schedules are read-only and shared.

## Decision

For each stream use the mean current-task negative log likelihood across the 96 steps. Score 1 minus C/B and summarize paired effects by their median within each family. Require >=2% median reduction, one-sided exact sign p <= 0.025 with ties as nonwins, and <=2% median worsening in mean original-task loss, independently in both families. Retention compares B with C and does not guarantee absolute preservation. Accuracy, first three steps, task endpoints and first versus second four tasks are diagnostics. Preserve failures. No change to the paper or existing frozen results.
