# Can the expert program start later than attention?

**Change only the activation interval of the three independently fitted [expert mixtures](ORDERS-RESULT.md).** A specialist that can start at the final reply marker could share a conversation prefix that the [attention program](ONSET-RESULT.md) needed to process itself. Repeated local changes to both selection and weighting may still redirect the final computation even without earlier edits to the prompt.

## Intervention

Use the three existing 3,160-byte packets without refitting or gain adjustment. Each takes a router vector before its sigmoid and adds 1.5 times the corresponding decoded row in the second and third core visits. Keep the original selection correction and use the shifted probabilities in the final mixture. Earlier prompt rows never receive the shift. The final prompt position and **every generated input** do. This applies to the unrelated questions too, before the first prediction. No semantic classifier, injected answer tokens or format fixes. Check a zero change against the original logits.

Check every valid earlier cache row, both surviving earlier convolution lags and the history size against unmodified execution. A matching digest here establishes compatibility for this prefix and shape only. Program identity, activation boundary and subsequent state must remain bound to the request. Neither a retroactive edit nor a production cache hit is tested. Charge 12,288 B of expanded offsets, temporary scores, live history and previous fitting work. A fixed policy encodes the interval, which a configurable runtime must also represent.

## Decision

First run order one. Stop if fewer than 12 of 16 complete native functions pass, if any earlier retained fact changes, or if earlier history differs. Otherwise run the other two orders unchanged. Require all three to pass and a range of at most two correct functions. This inherits the [two-family screen](CIRCUITS.md) for a new timing hypothesis. A miss retires this use of the final marker. A pass is only permission to measure complementary costs across new tasks. It leaves the earlier full-interval failure intact. Credit neither a quality advantage over ordinary declarations and four examples nor a scheduling advantage over external activation without the corresponding comparisons. No decisions on an autonomous compiler before the cross-task upper bound.

Verify TURN.sha256. Use the pinned six-thread environment, one checkpoint and 52 GiB peak. Run python3 -Bu turn.py NEW_DIRECTORY 1 on Jupiter for at most ten minutes. Grade privately on Mars using the unchanged open development evaluator. Only after passing, use a new output directory and argument 23 for twenty minutes maximum. Allow 4 MiB additional disk total. Use python3 -B turn_report.py turn01 turn02, substituting a dash for an ineligible repeat. No reserve access.
