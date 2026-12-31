North-star link: G4 replaces a working LoRA with a compact change written into Inkling's stored weights. Here [`k256b4`](../write/RESULT.md), a 262,080-byte file cut from Swift rank 4's change, faces rank 4 and stock on questions someone else wrote. If it gets at least as many right as rank 4 and as stock, costs less than stock in steps and in seconds, takes fewer steps than the simpler settings and leaves nearby abilities alone, it replaces rank 4 for G4.
Headroom check: on these 120 questions, stock at level 0.1 got 119 right in 52,125 decode steps ([#3 stage 1](../../state/RESULT.md)). Accuracy can only show damage, so the room is in steps and seconds, and rank 4's own saving here is measured, not assumed.

# On questions someone else wrote, does a 262 KB file replace Swift rank 4?

**Frozen 2026-12-21, before Swift rank 4 or any compact file answered any of these questions.** The [follow-up decision](../RESULT.md#follow-up-decision) asks for this test: separately written questions, stock at the same setting, simpler ways to shorten the thought, and the whole adapter, then a reversible replacement beside it, with installing and undo time, stored bytes, nearby behaviour and exact restoration.

**Questions.** The 120 bin questions of [#3](../../state/PLAN.md): drawn with the #3 author's own generator in its held-out wording and a private seed. The builder has not read their key. Swift was never trained, tuned or chosen on them. Stage 1 has run, and these two arms were added after its totals were read: those totals are the headroom above. They say nothing about how Swift or the file answers, and no setting of either was chosen from them.

**One process.** `swift-0.1` and `file-0.1` join #3's stage 2 in one process with nothing else of ours on Jupiter, taking turns batch by batch with the order turning each batch. [bins.py](../../bins.py) runs all six arms with the prompt #3 uses: the author's system message, then the thinking effort level, then the question. Three of stage 2's arms are this test's comparisons too. #3's own reading of its five checks is [its plan's](../../state/PLAN.md), unchanged; this page reads Swift and the file only.

| Arm | What is in the weights | Level | From |
| --- | --- | --- | --- |
| `stock-0.1` | nothing | 0.1 | #3, must give its stage 1 replies |
| `swift-0.1` | Swift rank 4, 3,367,288 bytes, installed as the [240-question run](../more/PLAN.md) installed it | 0.1 | here |
| `file-0.1` | `k256b4` (`a6e604a5…`), written into the stored float32 weights and taken out after each batch | 0.1 | here |
| `stock-brief` | nothing, the question ending "Think in under 30 words." | 0.1 | #3 |
| `stock-0.05` | nothing | 0.05 | #3 |
| `state-0.1` | #3's adapter | 0.1 | #3, not read here |

After each batch, every matrix the file names must hold its bits from before, and the matrices Swift replaced must be the same objects again. At the end, one hash over every attention matrix must match the one taken at the start. Otherwise bins.py stops and nothing is read.

**Nearby, after that process.** [near_file.py](near_file.py) asks the 60 [nearby questions](../more/NEAR.md) with `k256b4` written in, at once and after a thought at level 0.2. It is #7's worker, ask.py, byte for byte, as [near.py](../more/near.py) was for rank 4, so the answers pair with #7's locked stock answers question by question. Only what goes into the weights differs: ask.py's installer is replaced by the same write-in and take-out, with the same bit check. ask.py hashes the file it was given into its receipt, and it looks for that file under the name `adapter_model.safetensors`, so the run folder holds a copy of `k256b4` under that name, pinned by its hash. The run counts only if [near_valid.py](../more/near_valid.py) passes, with `k256b4`'s hash in place of rank 4's. Neither nearby arm reads seconds, so this may run beside #3's nearby check.

**Read as fixed now** by [read.py](read.py). A reply is right by the author's scorer, and the step gap's interval resamples the 20 sets, both as #3's [read.py](../../state/read.py) does.

Does rank 4 still help here? Both must hold:

- **T1, close:** at most 3 net losses to `stock-0.1`.
- **T2, fewer steps:** fewer decode steps than `stock-0.1` in total, and over 10,000 resamples of the 20 sets the middle 95% of the mean gap a question lies below zero.

`k256b4` replaces rank 4 if all six hold:

1. **As right as rank 4:** at least as many right as `swift-0.1`. This is the [goal](../../../README.md#project-goals)'s test.
2. **Close to stock:** at most 3 net losses to `stock-0.1`.
3. **Fewer steps than stock:** by the test in T2.
4. **Fewer seconds than stock:** fewer serving seconds than `stock-0.1`, with writing in and taking out counted. This is the measured test of whether the saving repays the edit.
5. **Undo exact:** every check above held, so the run finished, and each arm's receipt records the same start hash.
6. **Nearby:** at most 3 net losses to stock's 60 in each nearby arm, at once and after a thought, and after a thought a thought opened on at least 57 of the 60, as in #3's check 5.

It is G4's first replacement only if both of these hold too:

- **As right as stock:** at least as many right as `stock-0.1`. Under the owner's bar a replacement matches stock's thinking.
- **Beats the rivals:** fewer steps than each rival that is close to `stock-0.1`, by the test in T2, as in #3's check 4.

**Outcomes.**

- **T1, T2, checks 1 to 6 and both G4 checks hold:** `k256b4` is G4's first replacement. The result goes to the reviewers at the acceptance gate before it is called done.
- **T1, T2 and checks 1 to 6 hold, but a G4 check fails:** the file stands in for rank 4 here, but no G4 replacement is claimed. The result says which check failed and goes to the owner.
- **T1 and T2 hold, but a check from 1 to 6 fails:** the file does not replace rank 4 here. The next step fits each matrix's change on recorded inputs, not on the weights alone. That fit is frozen in its own plan before it runs.
- **T1 or T2 fails:** rank 4's saving does not carry to these questions at level 0.1. The file's readings are reported, but no replacement is claimed, and the result goes to the owner as a miss.

**Reported apart.** For each arm, by depth:

- right answers, right within 765, 766 and 768 steps, and right after a cut-off thought;
- decode steps, thought tokens, and thoughts opened and cut off;
- serving seconds.

For the file, also: the share of rank 4's saving it keeps, its bytes, how many weights it moves, how many stay off the grid, the seconds spent writing in and taking out, and after how many questions the seconds it saves repay one write-in and take-out.

Also reported: both rivals against `stock-0.1`, and the file and rank 4 against each rival by the steps test. The cheapest arm that is close to `stock-0.1` is named as the best choice here.

**Limits.** The file is rank 4's own change, coded smaller: it needs rank 4 to be made, and it is not a new function. Every arm is greedy, where the author sampled at 0.7. Rank 4 was measured at level 0.2 on its own questions. Here it runs at 0.1, the author's minimal effort, because that is where #3's arms run. Level 0.2 is not run. No reversible nonlinear function of this size exists here. The [weight-space fit](../../evidence/attn-fit1/RESULT.md) found that the shared-factor ones, at 18 KB, leave out 92% or more of rank 4's change, so none runs. Ordinary code answers every bin question exactly.

**Changed 2026-12-21, while the process ran and before any answer was read.** Both reviewers read the reading before any grading. One showed that a file 3 right short of stock, but as right as rank 4, would have counted as G4's replacement. The same reviewer showed that keeping 75% of rank 4's saving was a fixed cutoff, which the [goals](../../../README.md#project-goals) allow only when a deployment budget, a break-even sum or measurement uncertainty justifies it before fresh answers are opened. The other showed that a rival cheaper than both rank 4 and the file would not have blocked the claim, and that the nearby check after a thought did not ask for the thoughts to open, as #3's check 5 does. So the 75% check is now reported and decides nothing, the G4 claim also needs as many right as stock and fewer steps than each close rival, and check 6 needs a thought opened on at least 57. read.py and this page changed. bins.py, the pins, the questions and the arms did not.

**Runs.** [STATE.sha256](../../state/STATE.sha256) pins the process's runner, worker files, requests, both adapters and the file. [NEAR.sha256](NEAR.sha256) pins the nearby run's. The launchers check the pins before starting. Every answer is hashed and pushed before any is graded, and the seed and key stay private until then.
