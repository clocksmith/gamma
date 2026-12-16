# Copying a better span could address only twelve first disagreements on its own

**Of 67 missed calls, only 12 first went wrong by returning the wrong value under the correct field name.** This counts first visible disagreements for the 61/128 attention correction on [open assistant requests](DESKS.md). It is an error description. A different learning objective could change several decisions together.

[All four policies](EARLIEST-TABLE.md) · [Earlier scores](CALLS-RESULT.md) · [An easier copying test](CALL-FIT-RESULT.md)

## Where an intervention would have to act

One answer was malformed and eleven had the wrong action. Among the other 55 failures, 13 omitted an earlier expected field, five added one, twelve gave a different name to the correct value and thirteen differed on both. Six kept the right field name but extended the requested value, two stopped short, and four supplied a different span.

This differs from comparing total field counts. A list can have the right length even if it skips a requested item and adds another. The [checker](earliest.py) first checks format and action. At the first unequal pair it checks for an exact match later in either list, taking a skipped expected field first. Such a shift can include a permutation. It compares names and values only after ruling out that shift. A list that ends too soon misses a field. A list that continues too far inserts one.

The retrieved-example control showed eleven first span mistakes, 23 shifts, thirteen name mistakes and twelve combined disagreements. The concentration of errors outside literal copying persists with two different policies. Neither their intersection nor these totals establish why Inkling made an error.

## Recount

The private grader redecoded all 512 generations, checked the four sets against the original output and grade hashes and recomputed the partition twice. On the grading host run python3 -B earliest.py STUDY_ROOT OPEN_JUDGE TOKENIZER desk01 calls01. The [record](receipts/earliest.json) keeps only opaque IDs and classes. Run python3 -B earliest_table.py earliest.json to check and reproduce the public table. No training or reserve access.
