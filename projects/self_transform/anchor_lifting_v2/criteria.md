# Anchor qualification

Run `python3 score.py cases.json predictions.json > score.json`. Require exit
status 0 and JSON `pass` equal to true. A valid comparison failing the gate
still returns status 0. Invalid input returns 2 with an error and false pass.

## Inputs

Both files contain JSON arrays. Each case has a unique string or integer
`id`, a nonempty `prompt`, a nonempty single-line string `answer`, `skill`
and `split`. For each of `format` and `math` require 4 `support` and 16 `test`
cases. Require 16 `retain` test cases only. Score exclusively the 48 tests.

Each prediction has `id`, `arm`, and string `output`. For each test require one
`base` prediction with absent or null `specialist`. Also require predictions
for every combination of specialist (`format`, `math`) and arm (`icl`, `seed`,
`coord`, `lora`, `anchor`) for that test. Require 528 total. Missing, duplicate,
unknown or support predictions invalidate the comparison. Ignore extra
metadata. Disallow duplicate JSON fields.

## Scoring and decision

Take the output before the first LF or CR. Trim surrounding ASCII space
and tab only. Compare exactly with the supplied answer. Apply Unicode
case folding to both strings only for retain. Count empty outputs as wrong.
Report changes against base for each arm, specialist, and task. Include
the ID, expected answer and both raw responses for every fix or break.

All conditions must hold for each of the two specialists.

1. On its own skill, base accuracy lies between 10% and 80% inclusive
   (2 through 12 correct of 16). Reset LoRA gains at least two net correct
   over base.
2. On its own skill, anchor gains at least two net correct over each of
   base, ICL, seed, coordinate and reset LoRA. Compare specialized arms
   using the same specialist.
3. On each of the other skill and retain, the specialist's anchor preserves
   every case base got right. Gains elsewhere cannot offset a break.
4. All ten own-skill anchor comparisons must pass a single Holm step-down
   family at one-sided alpha 0.025. For each pair count anchor-only correct
   as wins and control-only correct as losses. Ignore concordant pairs.
   Use the exact upper binomial tail at wins with n equal to wins plus
   losses and probability 1/2, including the observed count. With no
   discordant pairs p equals 1. Sort the ten p-values ascending, multiply
   at rank i (one-based) by 11 minus i, take the running maximum capped at
   1, and require each adjusted value at most 0.025. Compute with rational
   arithmetic before rendering the report.
