# The compact edit goes into Inkling's stored weights and comes out bit for bit

**A mechanics trial, not a test of the skill.** Two [compact files](compact.py) made from the character adapter (#4) were written into the real model's stored weights by [written.py](written.py). Each answered 12 questions from the [first character draw](char/PLAN.md) at once and was then taken out. No rule was set in advance and none is applied. The first try stopped as the model began to load, because its folder lacked `verified.json`, the record of the model's checked hash; this is the second.

[Answers and receipts](evidence/written-trial2/OUTPUTS.sha256) · [Runner](written.py) · [Edit format](compact.py)

| File | Bytes | Matrices | Directions | Change left out | Changed | Restored | Weights moved | Left alone, off the grid | Undo |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `e512k` | 523,172 | 134 of 144 | 227 | 28.1% | 134 | 134 | 563,407,859 | 267,555 | 2.81 s |
| `e4m` | 4,193,612 | 144 of 144 | 1,913 | 2.9% | 144 | 144 | 643,603,845 | 273,637 | 2.91 s |

**Install and restore worked.** After each file went in, every matrix it names had a different bit fingerprint from before. After it came out, every one matched its fingerprint from before again, and every stored tensor was still the object loaded at the start. written.py checks both and stops otherwise. The 144 matrices are the adapter's six attention sites in all 24 blocks. A weight is moved only if it lies on the 2⁻²³ grid below 2 in size and is not a stored −0, so that subtracting the same steps restores it exactly. About 270,000 weights a file are not, and keep their stock value while the edit is in. That is a gap between the file and the adapter, not an undo error. The model's three-pass check showed no difference with either file in.

**Answers, question by question, against the locked answers of the [first draw](char/RESULT.md).**

| 12 questions at once | Right | Same reply as the adapter | Cut off at 160 tokens | Answer tokens |
| --- | ---: | ---: | ---: | ---: |
| Stock | 2 | 2 | 0 | 195 |
| Character adapter | 3 | 12 | 0 | 161 |
| `e4m` | 3, the adapter's three | 7 | 3 | 578 |
| `e512k` | 4, the adapter's three and one more | 5 | 1 | 273 |

The adapter's one gain over stock, a distinct-character count, holds with both files. `e512k` also counts the characters in `count-23-lower` right, where stock and the adapter did not. That is a net of one on 12 questions, not a repair, and the smaller file differs from the adapter's reply on 7 of the 12. These 12 cannot tell the files from the adapter by score.

**The files loop where the adapter does not.** With the 4 MB file, three replies repeat until the 160-token limit: `"srenl wl wl wl…`, `"7e7e7e…` and `"y,e,c,e,e,e,d,e,e,e…`. These are `odd_even-47-spaces`, `reverse-47-runs` and `after-47-runs`. The 512 KB file loops on `reverse-47-runs` alone. The adapter and stock end every reply. The 4 MB file leaves out only 2.9% of the change, so leaving change out does not explain this alone. This trial ran neither stock nor the adapter through written.py, so a difference between runners is not ruled out either. The loops are recorded, not explained. Before a compact file stands in for a real teacher, the same runner should answer with stock, the adapter and the file, and the skipped off-grid weights and the 4-bit codes should be tried apart.

## Next check, frozen 2026-12-20 before it ran

[one_runner.py](one_runner.py) answers the same 12 questions with stock, the adapter, `e4m` and `e512k` in one process, on the same batch, with the same prompts and decoder. The adapter goes in as ask.py's installer puts it and each file as written.py writes it. A file is said to loop on its own if, in this run, it is cut off on a question where the adapter on the same batch ends its reply. Also reported: how many of the stock and adapter replies match their locked replies from the 240-question runs, which shows whether they repeat across processes (a reviewer pointed out after the run that the 12 are the first batch of those runs, so this cannot show a batch effect); and for every arm, right answers, cut-off replies and answer tokens. Every stored tensor must be the one loaded after each arm, and every matrix a file names must hold its bits from before after it comes out.

## The loops are the files' own

[Answers and receipts](evidence/one1/OUTPUTS.sha256). In one process and one batch, stock and the adapter gave exactly their locked replies from the 240-question runs on all 12 questions, and each file gave exactly its trial2 replies. The 12 are the first batch of those runs, in the same order and lanes, so this shows the replies repeat across processes and runners; it says nothing about other batch neighbours. The same-process comparison below stands either way: the runner is not the cause. The adapter's settings file (`adapter_config.json`, `9457d79f…`, which sets its scale of 2) was not in the run's pin list and is recorded here.

| One runner, one batch | Right | Cut off | Answer tokens | Same reply as the adapter |
| --- | ---: | ---: | ---: | ---: |
| Stock | 2 | 0 | 195 | 2 |
| Adapter | 3 | 0 | 161 | 12 |
| `e4m` | 3 | 3 | 578 | 7 |
| `e512k` | 4 | 1 | 273 | 5 |

By the frozen definition, `e4m` loops on its own on 3 questions and `e512k` on 1, each where the adapter ends its reply. Every arm passed the three-pass check, every stored tensor was the one loaded after each arm, and every matrix came back to its bits. What remains to separate is the file's content, its 4-bit codes and the directions it leaves out, from the weights it skips off the grid.

## Next check, frozen 2026-12-20 before it ran: bits against directions against the grid

Two more files of the same adapter, made with the same [compact.py](compact.py): `f4all` keeps all 2,304 directions at 4 bits (4,901,032 bytes, 2.3% of the change left out) and `f8` keeps all of them at 8 bits (9,791,656 bytes, 0.01% left out). So most of `e4m`'s 2.9% is rounding to 4 bits, not directions dropped. one_runner.py answers the same 12 questions with stock, the adapter, `e4m`, `f4all` and `f8`, in that order, in one process. Read as fixed now:

- If `f8` ends every reply the adapter ends, the loops come from the change a file leaves out, and the bits are what to spend.
- If `f8` still loops where the adapter ends, what is left is the weights skipped off the grid and the rounding to whole 2⁻²³ steps.
- `f4all` against `e4m` shows what the 391 dropped directions add at 4 bits.

`f8` is 9.8 MB, larger than a compact edit is meant to be, so even a clean `f8` says only what the 4-bit rounding costs, not that a compact file works. #4 is dropped, so no further compact runs on it follow this one; the next compact file is made for a teacher that qualifies.

## Keeping every direction removed the loops; the grid did not cause them

[Answers and receipts](evidence/one2/OUTPUTS.sha256). Same process, same batch, same 12 questions. Stock, the adapter and `e4m` repeated their one1 replies exactly.

| One runner, one batch | Bytes | Right | Cut off | Answer tokens | Same reply as the adapter |
| --- | ---: | ---: | ---: | ---: | ---: |
| Stock | | 2 | 0 | 195 | 2 |
| Adapter | 39,162,321 | 3 | 0 | 161 | 12 |
| `e4m`, 1,913 directions, 4 bits | 4,193,612 | 3 | 3 | 578 | 7 |
| `f4all`, 2,304 directions, 4 bits | 4,901,032 | 4 | 0 | 156 | 6 |
| `f8`, 2,304 directions, 8 bits | 9,791,656 | 3 | 0 | 165 | 10 |

- **By the first frozen reading, `f8` ends every reply the adapter ends, so the loops come from change the file leaves out.** All three files skip the same 273,637 weights off the grid, so the skipped weights are not the cause.
- **At 4 bits, keeping the dropped directions removed the loops.** `f4all` keeps the 391 directions `e4m` drops and does not loop, though its 4-bit rounding still leaves out 2.3% of the change. On these 12, leaving out 2.9% with directions missing looped, and leaving out 2.3% with every direction kept did not. Three loops on 12 questions are too few to say this holds in general.
- **8 bits copies the adapter most closely.** `f8` gives the adapter's reply on 10 of 12 and its three right answers. `f4all` gets one more, `count-23-lower` again, a net of one and not a repair, and matches the adapter's reply on 6.

This ends the compact runs on #4. For a teacher that qualifies, the first file to try keeps every direction; spending bytes on bits comes after.

**Limits.** This shows the mechanics on the real weights, nothing about a skill. written.py times the undo but not the install, and records no peak memory. The edit is a quantized low-rank addition, the equal-size additive control in G4's terms, not a learned function. It needs float32 weights: stored in BF16 or quantized, the weights would need a different exact grid. #4 was dropped after two misses, so no replacement claim follows. The 12 questions come from a draw whose answers were already locked and graded.
