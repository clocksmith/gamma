# Would independent action and field predictions close the gap?

**Can an ordinary combination of existing outputs solve the six domains without another model edit?** Keep the [three original prompt comparisons](CATALOG.md) unchanged. Add a stronger comparison using all six [text methods](DESKS-RESULT.md), 32 [feature methods](FIELDS-RESULT.md) and, once available, all three prompt policies. Run each method once, using its own inputs. Never send a predicted call to any service.

## A limited composition

Copy just the action from method A. Append the complete ordered field list from method B. Keep that list exactly as B produced it, including values. No conditioning B on A, no rewriting, syntax recovery, reordering, field-level substitutions or selecting the right method from test labels at runtime. Require a valid source field list under the original grader. An incomplete language model answer cannot supply a correct action or field list. The combination is correct precisely when A got the action right and B got the fields right. Reproduce the original grade on every diagonal. Count a loss as well as a gain relative to the best single method. Break ties in input order.

A fixed pair can be deployed only by paying for both predictors and their shared inputs. A pair selected *on the panel* is an optimistic comparison. In addition to this number, disclose the unattainable upper bound obtained by picking a pair separately for each request, and count requests no source can supply with the correct fields or action. Compute results globally and separately with the domain given. No specialist claim from selection on known requests.

## Prior information and limits

After the 38 outside results were recorded, a first combination on Mars improved the single best 48/128 to 52/128. Across these methods 39 requests lack a correct field list and eight lack an action. The union of all combined successes must equal the intersection of the two component unions. Confirm again after the three generative controls, before evaluating specialist tiers. The existing prompt stopping rules stay fixed. If a fixed pair gets at least 80% in one domain, count that domain as already covered by an ordinary alternative in a later feasibility screen. If any fixed pair reaches 116/128 drop the ten-point quality claim too. Neither override rescues an earlier failure.

Run `python3 -B desk_pairs.py desk01` on the public receipts. Check PAIRS.sha256. No model work, transcript, reserved input or additional grading labels.
