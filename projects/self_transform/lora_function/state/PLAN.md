North-star link: G4 replaces a useful skill. Under the owner's bar, relayed on 2026-12-20, a replacement must match stock thinking at lower total cost, or beat it at comparable cost, without hurting nearby abilities. The [regime audit](../AUDIT.md) says to pick a target whose claim is cost, and to screen stock's thought first on questions someone else wrote. Adapter #3 claims the same answers in fewer tokens while Inkling thinks.
Headroom check: on the author's held-out questions, the release at minimal effort got 49 of 54 right in 453 generated tokens, every miss a reply cut off at 768, and the adapter got 54 in 250. Stage 1 measures that room on a fresh draw before the adapter runs.

# Does adapter #3 make Inkling's thought on bin questions cheaper?

**Frozen 2026-12-21, before any of these runs.** [erichyzhou/inkling-2-mini-state-tracking-lora](https://huggingface.co/erichyzhou/inkling-2-mini-state-tracking-lora/tree/e7d89a9e12010ef07a568a5c73725371b2e62624) is number 3 in the [ranking](../ADAPTER_RANKING.md): rank 16 on five attention sites in all 24 blocks, 120 matrices, which [the installer](../char/adapter.py) loads unchanged.

**Questions someone else wrote.** [make.py](make.py) draws 20 sets of six, 120 questions, with the author's own generator in its held-out wording and a new private seed. [halo_state/](halo_state) holds the author's generator.py, machine.py and readout.py byte for byte, from [ericzhou12/halo at c074088f](https://github.com/ericzhou12/halo/tree/c074088f07ec178ec424f24745a26b853947cf7e/competition/state_tracking) under Apache-2.0. It reproduces the published development and held-out files exactly. A set holds one question for each depth, the number of the 12 steps an answer depends on: 1, 2, 4, 6, 8 or 10. No drawn question repeats a published one. The builder has not read the key.

**Prompt.** [bins.py](../bins.py) writes what the author's chat template renders: their system message, then "Thinking effort level", then the question. The author's "minimal" effort is 0.1. The author's template, rendered with jinja2, gives the same text, up to the model's turn that bins.py opens after it, and [test_bins.py](../test_bins.py) holds it. Prompts run to 296 tokens. With 1,152 positions and 64 answer tokens, a thought has room for 786 to 800 tokens.

**Scoring, the author's.** A reply is right if, stripped, it is the number and nothing else, and it ended normally (readout.py's `is_right`). Decode steps are what bins.py counts, and every reading below uses them. The author's own budget is not claimed. Their script counts tokens from the model's turn marker through the end-of-sampling token. bins.py opens that marker in the prompt, takes the first token from the prompt's pass and stops at the end of the message. So a turn that ends normally counts 3 fewer here, and 765 decode steps are the author's 768 tokens. Right answers within 765, 766 and 768 steps are reported, as is any right answer given after a thought was cut off at its room.

## Stage 1: stock only

`stock-0` (at once), `stock-0.1` and `stock-0.2` answer all 120, taking turns batch by batch in one process.

- **Stage 2 runs only if** `stock-0.1` gets at least 12 more right than `stock-0`. Without that, the thought is not what the questions need, the cost claim has no rival, and #3 stops here. [read.py](read.py) refuses to read stage 2 unless stage 1 earned it.

## Stage 2: the adapter and its rivals

In one process, taking turns batch by batch with the order turning each batch, and with nothing else of ours on Jupiter:

- `stock-0.1`, which must give its stage 1 replies;
- `state-0.1`, the adapter in;
- `stock-brief`, the question ending "Think in under 30 words.";
- `stock-0.05`, half the effort.

Then [parts.py](../parts.py) answers the 60 [nearby questions](../ceam/RESULT.md#stock) after a thought at level 0.2, with the whole adapter in.

**Read as fixed now.** `state-0.1` qualifies as a teacher only if all five hold:

1. **Close:** at most 3 net losses to `stock-0.1`.
2. **Fewer steps:** fewer decode steps than `stock-0.1` in total. Over 10,000 resamples of the 20 sets, the middle 95% of the mean gap per question must lie below zero.
3. **Fewer seconds:** fewer serving seconds than `stock-0.1`, with installing and removing counted.
4. **Beats the rivals:** fewer steps, by the test in 2, than each rival that is also close by the test in 1.
5. **Nearby:** at most 3 net losses on the 60 nearby questions, against stock's 60, and a thought opened on at least 57.

**Pass:** #3 is a G4 teacher. A compact replacement is fitted to it and tested on another fresh draw, in its own plan. **Fail:** #3 stops.

**Reported apart.** For every arm and by depth:
- right answers, right within 765, 766 and 768 decode steps, and right after a cut-off thought;
- generated tokens, decode steps, thoughts opened and cut off;
- serving seconds.

Also for the adapter: the seconds spent installing and removing, and the questions gained and lost.

`stock-0.2` from stage 1 is reported beside `stock-0.1`, so the adapter is seen against the thinking level used elsewhere too.

**Limits.** Ordinary code answers every bin question exactly, so this is a test of the model's own thought, not of a skill code lacks. Stock and the adapter are both greedy here.

**Rivals not run.** A larger general model; thought caps, which lost answers in the [brief screen](../../brief/RESULT.md); and sampling, since every arm here is greedy where the author sampled at 0.7.

**Changed 2026-12-21, before any run.** A reviewer asked that seconds be compared in nanoseconds, not rounded; that the replay check compare the answer, ending, steps and thought, and refuse repeated ids; that the pass be called a G4 teacher, not the second; and that the limits and `stock-0.2` be stated. read.py and this page were changed; bins.py and the pins were not.

**Changed again 2026-12-21, while stage 1 ran and before any answer was read.** A reviewer found that a turn counted by bins.py is 3 tokens shorter than the same turn counted by the author's script, that an answer after a cut-off thought can still be right, and that the reader would read stage 2 after a failed stage 1. The step-count report and the stage order above were changed in read.py and this page. bins.py, the pins and the five checks were not.

**Changed 2026-12-21, after stage 1 was read and before stage 2 ran.** Two arms of [another plan](../swift/fresh/PLAN.md) join stage 2's process: `swift-0.1`, Swift rank 4 at level 0.1, and `file-0.1`, a 262,080-byte file cut from rank 4's change and written into the stored weights. They share the process so that `stock-0.1`, `stock-brief` and `stock-0.05` serve both plans, and so that seconds are compared within one process. They take their turns in the same rotation, and `stock-0.1` must still give its stage 1 replies. [bins.py](../bins.py) now takes `--swift` and `--file`, and checks one hash over every attention matrix after the parity checks and at the end. [STATE.sha256](STATE.sha256) now also pins compact.py, Swift's loader, rank 4 and the file. #3's arms, prompts, questions, five checks and read.py did not change.

**Runs.** Stage 1 may run beside another process, since none of its readings uses seconds. Stage 2 runs alone. Every answer is hashed and pushed before any is graded, and the seed and key stay private until then. [STATE.sha256](STATE.sha256) pins the runner, the worker files, the requests and the adapter, and the launcher checks them before it starts. [read.py](read.py) applies the readings above and was checked on questions drawn at a public seed.
