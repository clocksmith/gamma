North-star link: G4 replaces a working LoRA with a compact change written into Inkling's stored weights. Swift rank 4 is the one adapter that has [already saved thinking on fresh questions](../more/RESULT.md) that no simple setting saved, with no nearby damage. Here it is taken out and a compact file written in its place.
Headroom check: on the first 120 of those questions, stock got 118 right in 19,069 decode steps and rank 4 got 119 in 15,645, 82.0% of stock's. Accuracy can only show damage, so the room is rank 4's saving of 3,424 steps.

# Does a compact file written into the weights keep Swift rank 4's saving?

**Frozen 2026-12-21, before any of these runs.** A development check, on questions whose key the builder has read. It chooses which file, if any, goes to a test on fresh questions someone else wrote. It is not that test.

**Files.** [pack.py](pack.py) cuts each of rank 4's 96 matrix changes into its strongest directions and keeps those holding the most change a byte ([compact.py](../../compact.py)). No prompt, answer or model weight is read to make them. Rank 4's own file is 3,367,288 bytes.

| File | Bytes | Bits a code | Matrices | Directions | Change left out |
| --- | ---: | ---: | ---: | ---: | ---: |
| `full8` | 1,673,512 | 8 | 96 | 384 | 0.01% |
| `full4` | 837,928 | 4 | 96 | 384 | 2.2% |
| `k256b4` | 262,080 | 4 | 88 | 118 | 13.7% |

A file is written into the stored float32 weights in whole steps of 2⁻²³ and taken out by subtracting the same steps. A weight off that grid keeps its stock value.

**Runner.** [write.py](write.py) loads the model once. It answers the first 120 of the [240 questions](../more/requests.jsonl) at thinking level 0.2 with a 400-token thought cap, as [more.py](../more/more.py) did. For each batch of 12, each file is written in, answers and is taken out, with the order turning by one each batch. After each file, every matrix it names must hold its bits from before. At the end, one hash over all 96 matrices must match the one taken at the start. On the first batch, stock and rank 4 also run. They must give their [locked replies](../more/OUTPUTS.sha256) on all 12: the same choice, steps and thought. Otherwise that is reported first and no file is chosen. Another process of ours may share Jupiter, so steps are read and seconds are not compared.

**Read as fixed now** by [read.py](read.py), against stock's and rank 4's locked replies on the same 120. A file **stands in** for rank 4 if all three hold:

1. **Close:** at most 3 net losses to stock.
2. **Saves:** fewer steps than stock. Over 10,000 draws of the 40 question types, the middle 95% of the mean step gap a question lies below zero.
3. **Keeps the saving:** it saves at least 75% of rank 4's saving, so 2,568 steps or more.

The smallest file that stands in goes to the fresh test, in its own plan. Reported for every file: right answers, gains and losses against stock and rank 4, the same choice as rank 4, steps, thoughts opened and cut off, weights moved and left off the grid, and the seconds spent writing and taking out.

**If none stands in,** the file is not the problem to tune by hand here. The next step fits each matrix's change on recorded inputs, not on the weights alone.

**Not here.** Questions someone else wrote, nearby questions, rivals and seconds. These belong to the fresh test. So does the comparison with a reversible nonlinear function of the same size.

**Changed 2026-12-21, while `write1` ran and before any answer was read.** A reviewer asked that a partial run could not read as valid. read.py now also requires all 120 questions and a replay of exactly 12 for stock and for rank 4.

**Runs.** [WRITE.sha256](WRITE.sha256) pins the runner, the worker files, the questions, the adapter and the three files, and the launcher checks them before it starts. Every answer is hashed and pushed before any is read.
