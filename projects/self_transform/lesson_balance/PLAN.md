North-star link: Do confirmations still help the plain Inkling reader at the same retained count as corrections, and how much of the total change can each lesson explain when effects overlap?
Headroom check: Keeping all 97 corrections scored 82/160. Matching all feedback requires 22 more complete answers net, leaving 56 errors. Each job has at least as many confirmations as corrections. This comparison needs no new inference or GPU time.

# Does lesson count explain the difference?

The [first removal study](../lesson_removal/RESULT.md) compared 97 corrections with 223 confirmations. It found 73 changes on 24 distinct later requests. A removal from the full file answers a different question from adding the same lesson to a nearly empty file. This study changes neither the model nor the advice rule. It enumerates the retained sets that the earlier work did not compare.

## Matched comparison

Run the frozen medium reader on the same plain observations. For each of 20 jobs, retain every possible subset of 16 verified lessons in original chronological order. A correction means one or both original answers were wrong. Both fields travel together. Each retained lesson pair costs 3,856 bytes on top of 288 bytes of file overhead per job. Count all 16 feedback decisions even if some are discarded.

The primary comparison fixes the number of lessons to that job's actual number of corrections. Compare keeping all its corrections with the exact average over every equally large set of confirmations. Compare also to selecting uniformly from all 16 at that count. Weight each job equally. Report expected complete requests correct, job wins, ties and losses, plus repairs and regressions against no lessons. Show how many of the 22 lost answers the matched confirmations recover on average. Changing which examples are kept changes their content, difficulty and labels. The result isolates the effect of a storage policy on these cases. It cannot establish that a confirmation has an intrinsic advantage or that the same lesson could be relabeled as either type.

## Joint contribution

For each lesson, take its marginal change in correct answers over all possible sets of the other 15 lessons. Weight each of the 16 possible preceding counts equally, then each set at a count equally. This is the Shapley value for correct complete requests in the frozen reader. The subset always uses the original delivery order. A permutation determines which lessons precede the one being credited, never the order of the readout file. Check that credits sum exactly to the all-minus-none difference within each job. Report group sums and per-lesson averages. Include the entire expected curve for a uniformly selected subset at fixed count, without choosing a best count.

## Controls and costs

Before grading, match all 3,200 predictions from the earlier study and verify the source observation and catalog hashes. Check every matched pure subset directly with the original JavaScript operator. Use a second implementation to reconstruct the complete scores and exact fractions from the public packed votes. Time the CPU enumeration, verification and grading. Preserve all 1,310,720 subsets, including the empty set. Publish decisions only. Keep hidden states and learned records private. Do not estimate serving speed from offline enumeration.

This is an open analysis of the advisory files. It does not alter a model prompt, rerun old routing choices, authorize a retention policy or support promotion. No search for a winning subset, fit to later labels or new threshold is permitted.
