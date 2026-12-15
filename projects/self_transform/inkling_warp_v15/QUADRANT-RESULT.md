# Neighboring checkpoint blocks miss almost all the learned movement

**A seven-direction basis from contiguous neighboring quadrants captured 0.012576% of the installed change.** Even granting a separate set of arbitrary output coefficients at every sampled input, the available output span covered only 1.505216% of the change in linear response. The saved additive factors removed 99.997816% of squared response error directly. Do not build an installer for this specific reconstruction.

The distinction is substantial. Neighboring vectors captured 0.460205% of original weight energy, versus 0.005066% with random bases. This structure did little for specialization. The moving target was an actual masked Q/K/V edit that solved 15 of 16 functions. It was itself trained as a compact rank-one program. It supplies a test of reconstruction, without imposing its path on every possible new specialist.

## Checks

- [Frozen rule](QUADRANT.md) and [pooled comparisons](QUADRANT-TABLE.md). The movement, lead over random and response criteria all failed. Rounding an already weak fit cost very little. The failure occurred before rounding.
- Even the best individual site captured less than 0.068% of its update energy. The largest individual output bound was 6.43%. Neighbor directions beat the single seeded random basis on movement at 61 of 72 sites. This is one saved skill, with shared factors across layers. The sites are not independent experimental units.
- The **same** output bound for neighbor and own-quadrant singular vectors follows algebraically. Exchanging the left and right column blocks just swaps the two sets of basis columns used to span a given row half. Both methods get that union in this generous calculation. Their full two-sided reconstructions still differ.
- Undo used the original inverse. Full model and factual logit hashes matched after restoration. The 1,132,462,080-byte diagnostic copy is charged to the measurement.
- This closes the specified contiguous split for this target and budget only. Interleaved rows, other anchors, nonlinear changes, retraining on task loss and different successful directions remain untested by this result.

## Replay

Study 1910f6c15. Recount the [per-matrix results](receipts/quadrant01/events.jsonl) from this folder.

~~~sh
shasum -a 256 -c --quiet QUADRANT.sha256 CPU.sha256 MASK.sha256 QUADRANT-RESULT.sha256
python3 -B quadrant_report.py | cmp - QUADRANT-TABLE.md
~~~

On the same pinned [worker](HEMLOCK.md) run `nice -n 10 "$PYTHON_BIN" -Bu quadrant.py ../bundle.so` in the CPU environment with a fresh output log. Use only the original development prompts. The saved file and library digests, active probes, per-site input and movement digests, all 72 energy results and restoration permit an independent comparison.
