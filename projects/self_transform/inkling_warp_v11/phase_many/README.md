# Four public LoRAs fit in the same 144 projection arrays

**The capacity criterion passed for all 15 nonempty combinations. The movement criterion failed.** These are offline measurements on the original Inkling 2 Mini projection values converted from BF16 to binary16 and the complete numerical factor streams from four released adapters. There was no model scoring here.

The [measured allocation](TABLES.md) carries the entire 71,500,900-byte lossless library in each state, including any inactive adapters. All 4,080 local headers cost 542,640 bytes. Ambiguous starting values cost a further 47,727 to 226,365 bytes including rounding to whole bytes in each strip. The smallest remaining space was 8,175,372 bytes, with all four active. Both dividing by weight count and dividing by free capacity worked. Local decoding recovered the starting strip on every ordinary merge. This test measures capacity before encoding and verifying an installed library.

The [frozen movement comparison](PLAN.md) used the original six group laws. Averaging over all sixteen shifts of each four-bit command, the joint decoder beat the best shape-specific independent product in all 15 states, by 650,945.3125 to 3,109,053.875 changes. State A alone missed the required million. Giving a separate product to every starting point without charging to communicate that choice beat the joint decoder in all states. The [larger comparison](../phase_groups/README.md) covers every group law of this size. The [deployment protocol](../phase_fleet/PLAN.md) tests actual unshifted bytes separately.

## What stopped the first audit

For the 120 shared projections all available earlier ordinary hashes agree. The original scorer also expected the other 24 matrices to be byte-identical to the starting conversion when release D was inactive. It rejected nine of these in every such comparison. The update code adds positive zero even at an inactive location. The [independent source reread](zero.json) found **12 negative zeros in those nine projections**. Converting just those to positive zero reproduced every different ordinary digest. The starting digests still include the original signs.

We kept [the stopped scorer](assess.py), added [the new reference](positive_zero.py) and reused the original checks with the corrected expectations in [check_added.py](check_added.py). No weights, placements, measurements or thresholds changed. [Reproduction instructions](REPLAY.md) distinguish the original run from the follow-up reread. Timing and memory in the table describe the original measurement.
