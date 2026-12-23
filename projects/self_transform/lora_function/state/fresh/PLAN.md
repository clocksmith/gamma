North-star link: G4 replaces a working LoRA with a compact change written into Inkling's stored weights. Here `k512b4`, a 524,160-byte file cut from [#3](../RESULT.md), faces #3 and stock on questions nobody has opened. If it gets at least as many right as both, costs less than stock in steps and in seconds, takes fewer steps than the simpler settings and leaves nearby abilities alone, it is G4's first replacement.
Headroom check: on the last 120 questions stock got 119 right in 52,125 decode steps and #3 got 120 in 28,147. On [60 of them](../write/RESULT.md) the file got the same 60 right as #3 and kept 97.5% of its saving. Accuracy is near its ceiling, so it can mostly show damage. The room is in steps and seconds.

# On new questions, does a 524 KB file replace #3?

**Frozen before any arm answered any of these questions.** Two stages. The second runs only if the first says `qualify`.

**Questions.** 120 new ones: 20 sets of six, drawn by [make.py](../make.py) with the #3 author's generator in its held-out wording and a new private seed. None repeats one of the author's public questions or the 120 already opened. The file was cut and chosen before the draw was made. The builder has not read the key. [draw.json](draw.json) pairs the requests and the key by hash, since every draw reuses the same ids, and both readers refuse a key or a run that does not match it.

**The file.** `k512b4`, `a59dee0a…`, 242 directions in 114 matrices with 4-bit codes. It is written into the stored float32 weights before each batch and taken out after it.

## Stage 1: the screen

[screen_bins.py](../../screen_bins.py) asks `stock-0.1`, `state-0.1` (#3 whole) and `file-0.1` in one process with nothing else of ours on the machine, taking turns batch by batch. Level 0.1, window 1152, 64 answer tokens, `--max-losses 3`, as [SCREEN.md](../../SCREEN.md) says. It stops as soon as #3 or the file can no longer use fewer steps than stock, or once stock is done and the file has taken as long. Then the digest of `screen.json`, which binds every answer, is published before the key is opened, and [read_screen.py](../../read_screen.py) decides:

1. **Right:** the file gets at least as many right as #3, which is the [goal](../../../GOALS.md)'s test, and at least as many as stock.
2. **Fewer steps than stock,** in total and with the middle 95% of the mean gap a question below zero, over 10,000 resamples of the 20 sets.
3. **Fewer seconds than stock,** with writing in and taking out counted.
4. **#3 still helps here:** at most 3 fewer right than stock, and fewer steps by the test in 2. Otherwise there is no skill to replace.

## Stage 2: the rivals and nearby questions

Both parts may run side by side, since neither reads seconds.

- **Rivals.** [bins.py](../../bins.py) asks `stock-brief`, the question ending "Think in under 30 words.", and `stock-0.05`, half the effort, the same 120 questions. These are stock with fixed prompts. Nothing about them was or can be chosen from stage 1.
- **Nearby.** [near_file.py](../../swift/fresh/near_file.py) asks the 60 [nearby questions](../../ceam/RESULT.md#stock) with the file written in, at once and after a thought at level 0.2, paired with stock's locked answers. #3 whole got the same 60 as stock after a thought.

Their answers are hashed and published before they are graded. [read.py](read.py) then reads:

5. **Beats the rivals:** the file takes fewer steps, by the test in 2, than each rival that is at most 3 net losses behind stock.
6. **Nearby:** at most 3 net losses to stock in each nearby arm, and after a thought a thought opened on at least 57 of 60.

**Undo.** In every process, each matrix the file names must hold its bits from before once it is taken out. In stage 1, one hash over all 120 attention matrices must also match at the start and the end. Otherwise the process stops and nothing from it counts.

**Outcomes.**

- **1 to 6 hold:** `k512b4` is G4's first replacement: a compact, reversible change to the stored weights that stands in for #3. That is not a claim to be the best choice. Solved examples in the prompt and a nonlinear function of the same size are not tried here. The result goes to both reviewers at the acceptance gate before it is called done.
- **Stage 1 says `stop`:** stage 2 does not run. If #3 helped but the file did not match it, a larger file or another cut goes back to development. This draw is then open and is not used as unseen again.
- **5 or 6 fails:** the file stands in for #3 on these questions, but no G4 replacement is claimed. The result says which check failed and goes to the owner.

**Reported apart.** For every arm and by depth: right answers, decode steps, thoughts opened and cut off, and serving seconds. For the file: the share of #3's saving it keeps, its step gap to #3 with an interval, the seconds to write it in and take it out, and after how many questions the seconds it saves repay one write-in and take-out.

**Limits.** The exact undo is of the float32 weights the engine runs from, unpacked from the checkpoint. Weights off the 2⁻²³ grid are skipped and keep their stock value. Writing into the checkpoint's own bfloat16 is not tested. Seconds are compared only within stage 1's process. The file is #3's own change, coded smaller: it is not a new function, and it needs #3 to be made. Every arm is greedy at the author's minimal effort, where the author sampled at 0.7. The questions come from one generator, so this is one skill in one wording. Ordinary code answers every bin question exactly.

**Runs.** SCREEN.sha256 and NEAR.sha256 pin every input of the two processes that carry the file, and the rivals run from the first one's folder. The launchers check them and wait for more than 64,000,000 kB of free memory. The seed and key stay off the machine that runs the model.
