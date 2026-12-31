North-star link: G4 replaces a working LoRA with a compact change written into Inkling's stored weights. Here `k512b4`, a 524,160-byte file cut from [#3](../RESULT.md), faces #3 and stock on questions nobody has opened. If it gets at least as many right as both, costs less than stock in steps and in seconds, takes fewer steps than the simpler settings and has at most 3 net losses in each set of nearby answers, it passes this test. [Outcomes](#outcomes) says what G4 needs beyond that.
Headroom check: on the last 120 questions stock got 119 right in 52,125 decode steps and #3 got 120 in 28,147. On [60 of them](../write/RESULT.md) the file got the same 60 right as #3 and kept 97.5% of its saving. Accuracy is near its ceiling, so it can mostly show damage. The room is in steps and seconds.

# On new questions, does a 524 KB file replace #3?

**Frozen before any arm answered any of these questions.** Two stages. The second runs only if the first says `qualify`.

**Questions.** 120 new ones: 20 sets of six, drawn by [make.py](../make.py) with the #3 author's generator in its held-out wording and a new private seed. None repeats one of the author's public questions or the 120 already opened. The file was cut and chosen before the draw was made. The builder has not read the key. This is itself the fresh blind test that [SCREEN.md](../../SCREEN.md) asks for after a screen: one file is tested once, and stopping early can only fail it. [draw.json](draw.json) pairs the requests and the key by hash, since every draw reuses the same ids, and both readers refuse a key or a run that does not match it.

**The file.** `k512b4`, `a59dee0a…`, 242 directions in 114 matrices with 4-bit codes. It is written into the stored float32 weights before each batch and taken out after it. For the nearby questions it goes in once for each arm.

## Stage 1: the screen

[screen_bins.py](../../screen_bins.py) asks `stock-0.1`, `state-0.1` (#3 whole) and `file-0.1` in one process with nothing else of ours on the machine, taking turns batch by batch. Level 0.1, window 1152, 64 answer tokens, `--max-losses 3`, as [SCREEN.md](../../SCREEN.md) says. It stops as soon as #3 or the file can no longer use fewer steps than stock, or once stock is done and the file has taken as long. Then the digest of `screen.json`, which binds every answer, is published. `read.py check` then holds the run to this plan without the key. Only if it passes is the key opened, and [read.py](read.py) reads the answers with [read_screen.py](../../read_screen.py)'s rules:

1. **Right:** the file gets at least as many right as #3, which is the [goal](../../../README.md#project-goals)'s test, and at least as many as stock.
2. **Fewer steps than stock,** in total and with the middle 95% of the mean gap a question below zero, over 10,000 resamples of the 20 sets.
3. **Fewer seconds than stock,** with writing in and taking out counted.
4. **#3 still helps here:** at most 3 fewer right than stock, and fewer steps by the test in 2. Otherwise there is no skill to replace.

## Stage 2: the rivals and nearby questions

Both parts may run side by side, since neither reads seconds.

- **Rivals.** [bins.py](../../bins.py) asks `stock-brief`, the question ending "Think in under 30 words.", and `stock-0.05`, half the effort, the same 120 questions. These are stock with fixed prompts. Nothing about them was or can be chosen from stage 1.
- **Nearby.** [near_file.py](../../swift/fresh/near_file.py) asks the 60 [nearby questions](../../ceam/RESULT.md#stock) with the file written in, at once and after a thought at level 0.2, paired with stock's locked answers. #3 whole got the same 60 as stock after a thought.

The key is open by now, so a rival could be changed to help the file. `read.py lock` therefore makes one digest over both parts. It is published before anything in them is graded, and the reader refuses anything else. Then it reads:

5. **Beats the rivals:** the file takes fewer steps, by the test in 2, than each rival that is at most 3 net losses behind stock.
6. **Nearby:** at most 3 net losses to stock in each nearby arm, and after a thought a thought opened on at least 57 of 60.

**What check 6 can miss.** At once, stock gets only 28 of the 60, with no copies and no sums, so that arm can hide a loss and #3 was never asked it. Answers gained and lost are given by kind.

**Undo.** In every process, each matrix the file names must hold its bits from before once it is taken out. In stage 1, one hash over all 120 attention matrices must also match at the start and the end. Otherwise the process stops and nothing from it counts.

**What counts as this run.** Arms that agree with each other could all be wrong in the same way. So before any check is read, [read.py](read.py) holds every receipt to the settings above, the turns, the pinned files that a receipt names, the engine of the locked stage 2 run, and a three-pass difference of exactly zero. Stock's nearby answers and the nearby key must match the hashes published when they were locked. Anything else is refused, not graded. The launchers check the pinned files that no receipt names. If `read.py check` refuses stage 1, the key stays closed, and the fault is published before anything is repaired or run again. The nearby run must also show the same three-pass record as the file did in stage 1, which with the file's hash shows that the file was in. Two reviewers found these gaps before any arm answered.

### Outcomes

- **1 to 6 hold:** `k512b4`, a compact, reversible change to the stored weights, passes in #3's place on these questions. The sentence that says so also gives the share of #3's saving it kept and its step gap to #3 with the interval, since a file that keeps only about a quarter could still pass. It is not a claim to be the best choice.
- **G4's first result needs two more things.** [GOALS.md](../../../README.md#project-goals) says examples in the prompt must not already give the skill, and they have never been tried on this one. That test gets its own plan, with its prompt fixed on open questions. And two independent reviewers must accept the result.
- **Stage 1 says `stop`:** stage 2 does not run. If #3 helped but the file did not match it, a larger file or another cut goes back to development. This draw is then open and is not used as unseen again.
- **5 or 6 fails:** the file passed stage 1 only, and no replacement is claimed. The result says which check failed and goes to the owner.

**If a process dies** from an outside cause, such as a reboot or too little memory, its partial answers are set aside unread, and the same command runs again unchanged in a new folder. Decoding is greedy, so the answers cannot be picked. The result says that it happened. After the key is open this holds for stage 2 only. A stop by one of the worker's own checks is a result, above all an undo that is not exact: it is reported as a failure and not run again.

**A good file can fail check 1 by chance.** If the file and stock each miss 1 in 120 and #3 misses 0.3%, independently, the file is at least as right as both about 44% of the time. The rule is the goal's, so it stays. A failure by one or two answers is reported as what it is, and the draw is spent either way.

**Reported apart.** For every arm: right answers, decode steps, and thoughts opened and cut off, in all and by depth, and serving seconds in all. For the file: the answers it gains and loses against stock and #3, the share of #3's saving it keeps, its step gap to #3 with an interval, the seconds to write it in and take it out, and after how many questions the seconds it saves repay one write-in and take-out.

**Limits.** The exact undo is of the float32 weights the engine runs from, unpacked from the checkpoint. Weights off the 2⁻²³ grid are skipped and keep their stock value. Writing into the checkpoint's own bfloat16 is not tested. Seconds are compared only within stage 1's process. The file is #3's own change, coded smaller: it is not a new function, and it needs #3 to be made. Every arm is greedy at the author's minimal effort, where the author sampled at 0.7. The questions come from one generator, so this is one skill in one wording. Ordinary code answers every bin question exactly.

**Runs.** SCREEN.sha256 and NEAR.sha256 pin every input of the two processes that carry the file, and the rivals run from the first one's folder. screen.sh waits for more than 64,000,000 kB of free memory and then checks them. near_file.sh checks them, then stops unless more than 62,914,560 kB is free. The launchers do not know whether stage 1 qualified: the reader refuses stage 2 if it did not. The seed and key stay off the machine that runs the model.
