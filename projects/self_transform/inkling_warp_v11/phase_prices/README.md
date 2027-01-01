# What can a different decoder at every point buy?

We enumerated all price vectors in the [specified group families](PLAN.doc.jsonl). Give the alternative a free choice of decoder after seeing each four-coordinate starting position and before seeing the command. The same decoder need never serve another position. This oracle is stronger than a single optimized compiler for the stream.

| Ternary axes | All distinct profiles | Surviving profiles | Joint code better / tied / worse against the oracle |
|---:|---:|---:|---:|
| 2 | 96 | 16 | 0 / 20 / 16 |
| 3 | 353 | 48 | 0 / 34 / 20 |
| 4 | 899 | 112 | 1 / 33 / 47 |

The one joint win is the all-middle start on four ternary axes. The [volume bound](BOUND.doc.jsonl) there is 22 movements over 16 labels. The joint table attains 22. The best free independent contribution into any tested group needs 23. At zero through three middle axes the alternative attains the respective volume bounds 32, 26, 24 and 23. **The pointwise dominance conjecture fails.** It can still cost more to use any single group code on a whole stream. The actual count of each start determines the difference.

## Verification

Run `bash verify.sh` for the certificate checks. Use `WITH_TENSORS=1 bash verify.sh` for a new enumeration and binary comparison with one thread. Python 3.10 or later and NumPy are needed. The [parent enumeration](../phase_four/REPLAY.doc.jsonl) independently reconstructs the groups, counts and two reference optima. The code reads no model.

For t ternary axes the profile record length is 1 + 2N bytes with N = 2^(4−t) 3^t. The first byte indexes the five abelian groups and the one ordered law from the parent comparison. The next N bytes are the sum of the cheapest movement over all sixteen commands for each physical starting point. The final N bytes are the labels of a witness. The leftmost position is least significant, binary axes come first. The enumeration includes arbitrary orientation, endpoint order and label permutation. Removing a componentwise dominated price vector cannot lower any optimum on a histogram with nonnegative entries.

The [observed distribution comparison](../phase_many/PLAN.doc.jsonl) charges the same commands in all arms and gives the single-table group competitor an optimal choice separately per state and shape.
