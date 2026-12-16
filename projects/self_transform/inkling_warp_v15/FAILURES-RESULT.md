# Both constrained decoders missed 55 calls, including 37 wrong value lists

The [compact packet](TAPS-RESULT.md) got 57 of 128 and the [sixth-block readout](READ-RESULT.md) got 61. Both solved 45, only the compact packet solved 12 and only the ordinary readout solved 16. Even choosing the better complete answer per case would solve just 73. On 23 of the 55 shared misses they returned identical answers. On 27 both chose the right operation and missed the fields.

Both methods already return a known operation and one to four named, ordered, nonoverlapping word spans copied from the input. They use an explicit domain. The simulator expects mention order and the original English labels and words. It has no time or currency conversion, JSON types or missing-request class. A legal role can still be wrong for this operation. Dropping outputs for illegal JSON or normalizing the spelling of spans cannot repair these responses.

* The compact decoder returned too few fields on 32 of 128 and too many on one. Another 23 had the right number but different values. The six-block control returned too few on 20, too many on five and different values at the right count on 19.
* Even perfect names and roles with the emitted ordered value lists would solve only 72 and 84, respectively. This is an upper bound for relabeling the same lists. Allowing a different constrained search could change which lists are chosen.
* In the 192 fitting calls, 576 of 2,717 target tokens are copied values. Delimiters account for 572. The rest specify the operation, role or termination. Emphasizing values during fitting is a testable proposal. No result here implies how much that will help.

## Check

This is an error analysis of open development data. The two outside decoders read the unmodified checkpoint at different depths. Neither runs a resident attention edit. The [stronger composite control](CONTROLS-RESULT.md) selected with access to these scores already gets 67. Strictly exceeding 90% requires **116/128**. The three-step Grep contract change is a [different test](SCOPE-TRANSFER-RESULT.md).

On Mars, failures.py takes the open assistant directory, extracted states, read01 directory, fitted readout, processor packets, fitted full span decoder and pinned tokenizer, in that order. Two executions produced the same output bytes. We checked every predicted word span, its order, every reference span, 256 answer hashes and the original grades. The [public table](FAILURES-TABLE.md) is reproducible with python3 -B failures_report.py. Rebuilding the private predictions needs the original inputs and fits. No sealed data entered this comparison.
