# Two working LoRAs keep the same skill in different places

**The compact edit's skill is in the value matrices, and mostly in the core. The public LoRA's is in its experts across the model: the last six blocks need the others.** Development result on 16 known Hemlock requests. Four examples solve all 16. Rung 2.

[Plan](PLAN.md) · Locked outputs [1](OUTPUTS-1.sha256), [2](OUTPUTS-2.sha256), [3](OUTPUTS-3.sha256) · Grades [1](evidence/grade-1.json), [2](evidence/grade-2.json), [3](evidence/grade-3.json) · [Run log](evidence/locate01.jsonl)

Each cell is tasks solved, then how many of that specialist's own 15 repairs survive. Stock solves 0.

| Compact edit, 72 matrices | Only this | Without this |
| --- | ---: | ---: |
| Query | 0 (0) | 16 (15) |
| Key | 0 (0) | 15 (15) |
| **Value** | **15 (14)** | **0 (0)** |
| Stem, blocks 0–5 | 0 (0) | 15 (15) |
| **Core, blocks 6–17** | **12 (12)** | **0 (0)** |
| Coda, blocks 18–23 | 0 (0) | 13 (13) |

| Compact edit, value matrices only | Solved (repairs kept) | One-bit size |
| --- | ---: | ---: |
| Core | 5 (4) | 564 bytes |
| Stem and coda | 0 (0) | 564 bytes |
| Stem and core | 9 (8) | 612 bytes |
| **Core and coda** | **13 (12)** | **612 bytes** |
| All blocks | 15 (14) | 660 bytes |

**The core values are needed but not enough alone.** They keep 4 repairs, and the coda values lift that to 12 while doing nothing without the core. The [frozen rule](choose.py) picks core and coda values for the function fits: the smallest update that keeps at least 12.

| Public LoRA without its query, key and value updates | Only this | Without this |
| --- | ---: | ---: |
| **Experts, everything else off** | **16 (15)** | **0 (0)** |
| Vocabulary head, everything else off | 0 (0) | 15 (15) |
| Stem experts, with attention output and head on | 0 (0) | 16 (15) |
| Core experts, with attention output and head on | 1 (0) | 16 (15) |
| **Coda experts, with attention output and head on** | **16 (15)** | 10 (9) |

With the experts' output matrices removed it still solves 15. With their input matrices removed it solves 0. The updates that matter change what the experts compute from their input, not how they write the result back.

Every arm kept 15 of 15 unrelated facts, except the compact edit without its values, which kept 14. Stock weights were restored exactly at the end.

On the compact edit, query, key, value and core alone, and everything but the core, repeat [ST15](../inkling_warp_v15/BREADTH-A-TABLE.md) with the same counts. The other rows are new. 

**The public LoRA's coda experts do not work alone.** With every other update off:

| Experts switched on | Solved (repairs kept) |
| --- | ---: |
| All blocks | 16 (15) |
| Coda | 0 (0) |
| Coda, input matrices only | 0 (0) |
| Stem and core | 3 (2) |

The coda row of 16 in the table above depended on the attention output and head updates being on. [The next split](locate_pairs.py) tests what the coda needs beside it.

## Reweighting a matrix's own directions cannot copy the compact edit

Another idea was to change how each stored matrix treats its own directions, as any function of its singular values would. [This bound](spectrum.py) gives that method its best possible weight for every direction, 1,024 free numbers per matrix, on the 18 chosen value matrices.

| Share of the edit's change left unexplained | 12 fitting requests | 4 held requests |
| --- | ---: | ---: |
| Every direction's weight free | 75.1% | 75.8% |
| Same, with the directions paired at random | 74.9% | |
| One-bit translation, 612 bytes | | 44.2% |

The free method loses by a wide margin, and the matrix's own pairing does no better than a random one. This comparison is exploratory, because the four held requests also chose which translation to keep. Changes that mix different directions are not covered. [Run log](evidence/spectrum.jsonl).

**This target favours translation.** The compact edit is one shared row vector times one shared column vector per family, the same form translation stores, at one bit per entry instead of eight. Functions of the weights are asked to copy something made without them. A loss here says little about a LoRA whose updates differ by matrix. [The draft plan for one](PUBLIC.md) is next.
