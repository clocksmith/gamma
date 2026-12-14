# The strictly local row code failed. Change the unit of recovery.

The [original row test](PLAN.md) failed in [the locked NumPy encoder](https://github.com/clocksmith/gamma/tree/570a00170/projects/self_transform/inkling_warp_v12/integer_bridge) with a capacity exception before any write to a live model. A [separate pass](refusal.py) through the entire alphabet and all 6,912 rows counted failures in 7, 4 and 1 rows at the three depths respectively. All twelve chose step 2⁻¹⁵. The worst shortfall was 2,785 bits. This is not a failure of a timing or language test. There are many more carriers than fields across all rows.

## Second development attempt

Use the same 32 consecutive rows as one hash leaf in the previous CPU runtime. Keep the original scales, fields, all four packet files and every arithmetic and error requirement. Concatenate the same ordinal fields, in row order and then column order. The one change is to draw carriers from all 32 rows in the block, ordered first by column and then by row to distribute the changes. Assign one bit to each of the first eligible carriers. The proof is the same with the group taking the place of the row. The other columns and the carrier membership are unchanged, so both field lengths and donor order are still known when recovering. Refuse a block if its total demand exceeds the common pool or the 32,768-bit recovery scratch limit. Test exactly this block geometry, with no search over tile sizes.

A grouped inverse has a cost. A row in a group can no longer be decoded in isolation. The ledger, canonical integer installation and final BF16 digest tests all remain mandatory. No alteration to the rank trial or previously admitted arithmetic results.
