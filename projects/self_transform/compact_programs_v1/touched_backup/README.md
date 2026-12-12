# When to copy the touched blocks

This is a timing addendum to the [closed character experiment](../README.md). No new fitting, language scoring or search. Both language selections used the same 48 edits. Both fixed searches also agreed. Each distinct packet appears once. The stress packet is a mechanical control.

**The useful choice depends on the footprint.** The selected program touches one column globally, reaching every 54-byte context row. Reversing it saved space and slightly beat the tested sparse copy. For the fixed packet with a reusable address list, copying 96 weights won on latency. The copy uses 192 bytes for values alone. Rewinding to edit 24 favored the inverse in all three cases.

## Measured costs

Warm median ns over 40 groups of 500 trials after 1,001 warmups per method on one Apple Silicon Mac. Orders rotate. Each full cycle begins at the original table and ends there. Copy methods save the deduplicated union once, apply the identical 200-byte packet and restore. The inverse applies then reverses. Row and cell indices are precomputed for the first table. The last two columns include rebuilding those indices inside every cycle with a bitmap and linear scan. A full row union uses one bulk copy on the reusable path.

| Packet | Apply + inverse | Rows | Individual weights | Whole table | Build + rows | Build + weights |
|---|---:|---:|---:|---:|---:|---:|
| Selected | 1,597 | 1,877 | 1,794 | 1,872 | 3,701 | 5,241 |
| Fixed | 294 | 274 | 225 | 1,292 | 463 | 3,445 |
| Stress | 2,543 | 2,483 | 3,022 | 2,423 | 4,842 | 7,128 |

**Intermediate rewind only, ns.** Start after edit 48 with the original backup already available. Invert the last 24 instructions, or restore and replay the first 24. No additional packet, intermediate cache or initial save is timed here. Edit order affects this comparison. An extra halfway checkpoint or another address encoding could change the ranking.

| Packet | Invert suffix | Rows | Individual weights | Whole table |
|---|---:|---:|---:|---:|
| Selected | 106 | 1,325 | 1,021 | 1,334 |
| Fixed | 76 | 125 | 106 | 685 |
| Stress | 544 | 1,481 | 1,486 | 1,423 |

## Bytes held

All paths read the same 39,366-byte live table and 200-byte forward packet, including locations and strengths. Inverse needs zero additional data buffers. Backups below add original values plus one uint16 count and sorted uint16 indices, except that the implicit entire table requires no indices. A cell touched twice and ultimately unchanged still needs coverage. That explains 1,093 touched versus 1,092 changed in the selection.

| Packet | Rows | Row values + addresses | Cells | Cell values + addresses | Peak packet + cell backup | With cell planning |
|---|---:|---:|---:|---:|---:|---:|
| Selected | 729 | 39,366 + 0 | 1,093 | 2,186 + 2,188 | 4,574 | 4,850 |
| Fixed | 48 | 2,592 + 98 | 96 | 192 + 194 | 586 | 2,856 |
| Stress | 729 | 39,366 + 0 | 2,271 | 4,542 + 4,544 | 9,286 | 9,286 |

Planning reuses the value buffer for a 92-byte row or 2,461-byte cell bitmap, rounded up to even capacity. Building row lists from scratch retains 1,460 address bytes for 729 rows or 98 for 48, yielding 41,026 or 2,890 bytes including the packet. Compiler-reported static stack adds up to 144 bytes per cycle on each path (64 + 80), and 48 for midpoint rewind. Counts exclude the common live table, harness, verification arrays, allocator overhead and any library-internal stack. No heap allocation during timing. These are implementation costs, not lower bounds or process RSS.

Run `python3 -B run.py /tmp/new-costs.json` from here with NumPy and clang. The script verifies the original receipt, checks all 49 forward hashes with independent address decoding, checks every timed final and midpoint state byte-for-byte, and checks planned indices and saved originals. [Receipt with raw group means](receipt.json) · [Native comparison](bench.c). Timings vary. These are hot-cache measurements on three known packets.
