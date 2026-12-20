North-star link: [G4, replace one specialist](../GOALS.md#replace-one-specialist). At 612 bytes the curve and translation each kept one repair, so that size could not separate them.
Headroom check: an exact copy keeps 12 of the 15 repairs and these files keep 1, so there is room for both to rise and for one to lead.

# Same files, full strength

**Why.** Least squares makes a rough copy weaker to lower its error. Both one-bit files changed the fact probes by 1.2 and 1.3, against 2.0 for the eight-bit file that keeps 11. ST15's [496-byte edit](../inkling_warp_v15/BITS-RESULT.md) matched the strength of what it copied, had 46% squared error and still solved 12 to 15.

**Change.** [rescale.py](rescale.py) sets one gain per matrix so the change is as strong as the original on the 12 fitting requests. Signs, curves and file sizes do not move. The same three files are installed with no LoRA. The eight-bit file should not change much, and checks the step.

**Reading it.** The replacement rule in [FIT.md](FIT.md) applies as written. If neither one-bit file reaches 4 repairs, strength was not the problem and 612 bytes stays too small. This idea came after seeing the first result on these same requests, so it is exploratory either way.
