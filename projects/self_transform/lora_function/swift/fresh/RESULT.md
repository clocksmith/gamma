# On questions someone else wrote, the 262 KB file keeps rank 4's answers but not its saving, so it does not replace rank 4

**`k256b4` misses, by the reading [fixed before any answer was read](PLAN.md).** It got all 120 right, against 117 for Swift rank 4 and 119 for stock. But it kept 27% of rank 4's step saving, too little to tell from no saving at all, and it took more seconds than stock. Two of the six checks fail, so it does not replace rank 4, and G4 is not met.

**Rank 4 is not the best choice here either.** It takes fewer steps than stock at the same level. But it takes more seconds than stock, and no fewer steps than asking stock to be brief, which needs no change to the weights.

[Locked answers](../../state/OUTPUTS.sha256), pushed before the key was read · [Reading](evidence/stage2-read.json) · [Reader](read.py)

| 120 bin questions, one process | `stock-0.1` | Rank 4 | `k256b4` | `stock-brief` | `stock-0.05` |
| --- | ---: | ---: | ---: | ---: | ---: |
| Right | 119 | 117 | 120 | 118 | 119 |
| Gained, lost against stock | | 0, 2 | 1, 0 | 0, 1 | 1, 1 |
| Decode steps | 52,125 | 48,589 | 51,156 | 47,964 | 49,211 |
| Middle 95% of the step gap a question, against stock | | −57.4 to −3.8 | −30.8 to +14.1 | −53.8 to −16.2 | −45.4 to −6.4 |
| Serving seconds, switching counted | 6,356.9 | 6,542.0 | 6,708.3 | 6,247.2 | 6,250.7 |
| of which switching | 0 | 1.7 | 53.0 | 0 | 0 |
| Thoughts opened, cut off | 120, 3 | 120, 5 | 120, 2 | 120, 3 | 120, 1 |
| Right within 765 steps | 116 | 114 | 115 | 117 | 118 |

**Does rank 4 still help here?** Both tests hold: 2 net losses to stock, where 3 are allowed, and 3,536 fewer steps with the whole interval below zero.

**Does the file replace it?**

| Check | Result | |
| --- | --- | --- |
| 1. As right as rank 4 | 120 against 117 | holds |
| 2. Close to stock | 1 gained, none lost | holds |
| 3. Fewer steps than stock | 969 fewer, but the interval crosses zero | **fails** |
| 4. Fewer seconds than stock | 351 more, 53 of them switching | **fails** |
| 5. Undo exact | every check held | holds |
| 6. Nearby | not run | open |

**G4's two checks.** As right as stock holds. Beating the rivals fails: both are close to stock, and the file took 3,192 more steps than `stock-brief` and 1,945 more than `stock-0.05`.

**The run counts.** `stock-0.1` gave its stage 1 replies on all 120. The file moved 334,786,540 weights and left 188,456 off the grid, as before. After each batch every matrix it names held its bits from before, and one hash over every attention matrix matched at the start and the end.

**What it means.** On Swift's own questions the same file kept 83% of the saving ([write1](../write/RESULT.md)). Here it kept 27%, and it made the same choice as rank 4 on 117 of 120. It took 2,567 more steps than rank 4, with an interval from +2.5 to +41.8 a question, so the loss is measured and not noise. What the cut left out was 13.7% of the change in the weights, and on these questions most of the saving went with it. The file's seconds never repay the edit here, since it saves none.

**Skipped, because no result could change a decision:**

- **The file's nearby run.** Checks 3 and 4 have already failed.
- **The [fit on recorded inputs](../fit/PLAN.md), which this plan named as the next step for this outcome.** It aims to copy rank 4 more closely. Here rank 4 itself took more seconds than stock and no fewer steps than `stock-brief`, so even an exact copy would fail check 4 and the rivals check. The draft and its tests stay for a teacher whose saving is worth copying.

**What it does not show.** Level 0.2, where rank 4 was measured before, and sampling. Rank 4 against `stock-brief` is +625 steps with an interval from −18.0 to +29.5 a question, so neither is shown to be cheaper than the other.

**Next.** Swift stops here. [#3](../../state/PLAN.md), the adapter these questions were written for, is read from the same run on its own page.
