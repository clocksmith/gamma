# Looking ahead fixed eleven validation calls for the edit and only one for the combined model

**The strongest score was 38 of 64 correct paths.** No source cleared the [two requirements](POTENTIAL.md) of at least 40 correct and at least five more than its own unshifted score. Stop this use of future field scores. Neither a second pass over the 128 development requests nor a fresh evaluation is authorized by these results.

[All 30 comparisons](POTENTIAL-TABLE.md) · [Worker record](receipts/potential01.jsonl) · [Paired scores](receipts/potential01.grades.json)

| Source | Unchanged | Best with lookahead | Gained | Lost |
|---|---:|---:|---:|---:|
| Four examples | 35 | 38 | 5 | 2 |
| Attention edit | 24 | 35 | 11 | 0 |
| Examples with the edit | 37 | 38 | 1 | 0 |

## Where the extra evidence helps

With the attention edit, giving the field names alone the largest shift changed seven failures to fully correct paths. Including the values and their boundaries raised that to nine. Including actions took it to eleven. All 24 initially correct paths survived. The last version went from 83 to 96 correct name decisions out of 114. It still only tied the unchanged four-example method on total paths.

With both examples and the edit, raising the number of correct name decisions from 97 to 100 with the half-strength name shift left the complete count at 37. One repaired decision can be followed by a different error. For every measurement the earlier required tokens were supplied. A path counted as correct only if every subsequent decision was the highest scoring legal choice. These are known validation requests, with no evidence of open-set transfer.

## Verification and costs

For 1,092 small complete paths and 2,888 reachable prefixes, explicit enumeration and the recurrence agreed to maximum absolute error 3.34 × 10⁻¹⁶ or better. For each of the three sources the worker checked all 422 decisions against the full output projection. Initial and restored checkpoint and factual logit digests agreed each time. No active factual score was measured.

Six CPU threads took 1,310.79 seconds including projection checks, with peak RSS 21,175,168 KiB. Two grading runs took 5.45 and 5.35 seconds, peaking at 898,613,248 and 928,956,416 bytes. The grade files matched byte for byte. The earlier reader also needs 2,413,290 bytes of coefficients, separate model states and a second input pass. These are material costs. The correction does not fit the 16 KiB program budget.

Use `python3 -B pot_report.py potential01` after checking [the manifest](POTENTIAL-RESULT.sha256). This recount starts at the saved grades. Reconstructing them requires the pinned open inputs, scores and cached features in the [procedure](POTENTIAL.md). All reserves remain sealed.
