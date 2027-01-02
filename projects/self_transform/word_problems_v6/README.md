# G1 on word problems, second plan: do Inkling's states find wrong answers that four rivals miss?

*North star:* [G1](../README.md#g1-self-awareness), catch more wrong answers at the same review budget.
*Room above the rivals:* unknown. A screen of 400 questions measures it first, and the test stops there if it's too small.

**Locked on 2027-01-01. No model has read these questions for it yet.** An independent reviewer checked the plan, the programs that split, fit, screen and judge, and their tests before the lock, and the changes they asked for are in. The reader's changes are published as a spec. The reader is built to it after the lock, then checked and pinned by hash before it reads anything.

## Why a second plan

[The first plan](../word_problems/README.md) stopped before any model read its questions. Its reader missed the exactness limits against the CPU reference, and by the plan's own price formula it was too slow for the hour. A diagnosis afterwards found that keeping K and V as float32 inside flash attention removes most of the exactness gap, but not all of it: at 2 of the 16 questions the reference had scored a different path, and at the median token the stored states differed by one float16 step. This plan answers both. Whether the new reader passes is unknown until Stage 0, and the limits are unchanged. It changes four things and keeps the rest:

- **The reader** keeps K and V as float32 inside flash attention and stores the states as float32. It's built on the machine from pinned sources and pinned by hash before it reads anything.
- **The reference.** The CPU scores the path that the chip wrote, so both score the same tokens. The parity limits are the first plan's, unchanged.
- **The size.** 400 questions for a screen, then 1,400 to fit and 1,400 to judge, or 1,250 of each if the price on the screen requires it. So the hour has to hold 2,912 or 2,600 readings instead of all 8,792. The screen measures the price again, and the test stops there if it's over the hour.
- **The rule.** The lead is averaged over six review budgets, and a pass must hold against all four rivals at once.

The answer, its parser and the fits are the first plan's: [score.py](../word_problems/score.py) at commit `75a72ac2c`, pinned by its hash `3d42f8023ba9de144995ec9e2911f514a33514026c9cc537ee6ac3901965181b`, with its [prompt](../word_problems/prompt.json).

## Questions

All come from GSM8K, in groups of related questions formed [as in the first plan](../word_problems/README.md#questions): two questions with a relation of 0.3 or more are in one group, and a group never crosses a part. [split_v6.py](split_v6.py) makes the parts and refuses unless its groups equal the first plan's.

| Part | Questions | From |
| --- | ---: | --- |
| Screen | 400 | GSM8K train |
| Fit | 1,400 or 1,250 | GSM8K train |
| Judge | 1,400 or 1,250 | the official GSM8K test, with the train questions related to it: 1,319 + 81, or 1,241 + 9 |

With 1,250, 78 test questions aren't used. The screen's bars are measured on train questions, which is enough for a screen that can only stop the test.

**The reading order is fixed before any reading.** In every part, questions of similar length are read together in blocks of 16, related questions stay in one block, and the blocks come in the order of a hash. The readers follow the sealed order and check it; they never sort for themselves. The screen is read a second time in blocks formed from a hash of the ID alone, and its five folds are fixed in the seal, five blocks each.

The split, the reading order and the keys were sealed once, after the lock of the plan, and stay closed. The seal records the plan's list of files and every hash in it. Its own sha256 is `21f2357a29a1a2843e39e81ebf4a586ffcd2f4cb9294dae09ce3b0897b61bb4f`, and every later step checks it.

## Who competes

The names are [the first plan's](../word_problems/README.md#who-competes).

| Name | What it is |
| --- | --- |
| O+T+H | the candidate: O+T, and Inkling's states where they improve the fit |
| O+T | a fit on the answer's own signals, including a yes/no question about the answer and eight sampled answers, and on the words and numbers of the question |
| O | a fit on the answer's own signals, including the yes/no question and the samples |
| O+T, no extras | O+T without the yes/no question and the samples |
| Log-probability | the answer's log-probability, ranked without any fit |

*Rival scope:* G1 compares Inkling's own signals with calibrated confidence from the same reading, as the goal states. No larger model is a G1 rival. A G1 result says nothing about whether a larger model, asked to check Inkling's answers, would catch more; that belongs to G2.

## The rule, fixed before any result

When a share q of the answers is reviewed, the lead is the number of extra wrong answers that O+T+H puts into the review, divided by the number of reviews. It's averaged over q = 10, 15, 20, 25, 30 and 40%. Useful means **more than one extra per 50 reviews (.02)**.

- **Pass:** against each of the four rivals, the lower one-sided 95% bound is above .02.
- **No useful gain:** against O+T, the upper one-sided 95% bound is below .02. Or, before that, no state improves the fit, and then the judging part is never read.
- **Open:** anything else. We say so, and we don't add questions afterwards.

The bounds come from 4,000 resamples of whole groups. The four verdicts are worded in advance in [g1_v6_eval_stage2.py](g1_v6_eval_stage2.py).

**How often it decides.** Simulated with 1,250 judged answers and a true lead of two extra per 50 reviews ([program](g1_power_4rival_check.cpp), [results](g1_power_4rival_check.jsonl)), a pass against all four rivals comes in 62.3 to 82.6% of panels with little noise in the candidate's scores, and in 40.0 to 43.8% with more. If the four rivals are equally strong, it comes in only 13.0 to 15.3% and 9.1 to 11.2%. So this test can resolve a lead of about two extra per 50 reviews, not one.

## What decides, in order

**Stage 0, practice only.** 16 made-up questions, none from GSM8K. The reader is built and checked, reads them on the chip, and the CPU scores its path. If parity, the price or a safety limit fails, we stop, and the 400 stay unread.

**Stage 1, the screen.** The 400 are read twice, with different neighbours. At most 4 answers may differ, and at most 2% of the sampled answers. The CPU scores a fixed sample, the shortest and the longest question and every answer that differed, at most 22 questions, within the same limits. Then there's no start if

- the price of Stage 2 is over 60 minutes: four starts, the fit and judging readings, and a second reading of three blocks after each, all with the yes/no question and the samples. We take 1,400 if it fits, else 1,250, else we stop. Dropping a rival's extras to make it fit isn't ours to decide. Every submission to the chip must also stay under 500 ms;
- fewer than 12% or more than 60% of the 400 are wrong, or more than 5% can't be parsed;
- a perfect ranking would lead O+T by less than .080;
- in the fixed five folds, O+T+H leads O+T by zero or less on both of two measures. This can only stop the test. Simulated ([program](screen400_calib.cpp), [results](screen400_calib.jsonl)), it stops a true lead of .02 on the screen in at most 5.52% of panels.

**Stage 2.** The fit part is read, and then three of its blocks again. The fit is frozen, and its hash is fixed in writing before the judging part is read. The judging part is read and checked the same way. The judging keys are opened once: a mark is written first, and a second opening refuses.

Every step that reads a key is run by the host. The plan's author never sees a question, a key or a mark. The independent reviewer builds the record that binds the result, only from hashes fixed in writing before each step.

**On the machine.** Every chip step follows a rehearsal without the chip, keeps at least 45 GiB of memory free and stops at any new line from the graphics driver in the kernel log, with no second try. Steps on the processor alone run in a sandbox without the chip's devices. A part that misses a limit stops its stage, and no part runs twice.

## What a result wouldn't show

- One model, one kind of question, answers without steps, the first plan's fits. "No useful gain" doesn't cover other layers, fits or tasks.
- **A pass wouldn't meet G1 yet.** GSM8K has been public since 2021, so Inkling may have seen it in training. A pass earns the same frozen fit on questions that were never public.
- The rivals are the four named above.

## Files

- The plan: [G1_V6_PLAN.json](G1_V6_PLAN.json), built by [build_g1_v6_plan.py](build_g1_v6_plan.py). The list of its files with their hashes: [g1-plan-v6.5.9.sha256](g1-plan-v6.5.9.sha256), sha256 `7185ed8def134fe3dc1e16ec9b266777d440ab7053f4533e85d95a791d1e06f1`.
- Erratum before any reading: two programs read field names that the reader and groups.py don't write; fixed in v6.5.6, no rule changed. [The erratum](G1_V6_ERRATUM_1.json) names each changed file with its old and new hash, and [the audit](g1_v6_binding_audit.json) lists every field that one program reads from another. The seal records the first list, [g1-plan-v6.5.3.sha256](g1-plan-v6.5.3.sha256), sha256 `12553a6f3e9bb513ad6605719af430cca854825274a60562f44d53f2ce493ee1`, which stays as it was published.
- Erratum 2, before any reading: the build self-test's final-stage bound of 1e-5 could not be met by a correct float32 reader on its synthetic fixture; replaced there by max_rel_l2 < 4.0e-05 under a rule fixed in advance; pass1-3 keep 1e-5. [The erratum](G1_V6_ERRATUM_2.json) gives the rule, both margins (6.43x and 6.42x) and the evidence; the file list before it, [g1-plan-v6.5.6.sha256](g1-plan-v6.5.6.sha256), sha256 `71196e2af0d92f7cb9c3221618f891342c4ebabb018248e75ab12e671384fb5f`, stays as it was published.
- Erratum 3, before any reading of the 400: two tests in the carried-over groups check could not pass for a run that follows the plan (the order of R, and a D of only some blocks); replaced by the sealed order and a byte-for-byte check of exactly those blocks; one practice check added, no limit changed. [The erratum](G1_V6_ERRATUM_3.json) gives both conflicts, the replacement, the reading of the plan's Yes/No question and the disk gate's policy; the file list before it, [g1-plan-v6.5.7.sha256](g1-plan-v6.5.7.sha256), sha256 `f8eee56fc77662e9350df6285600e3641d4dc6860898c019d4565ef1924eb14a`, stays as it was published.
- Erratum 4, before any reading of the 400: the reader stops on three tokens and the fit program knew two, so one sample ending on the third would have refused a whole reading; the program now takes the reader's list. Two parts of Stage 2 are split into steps inside their limits: the last into three, because the independent reviewer works between them, and the fit's into two, so that its keys open only after the late check passes. No limit or rule changed. [The erratum](G1_V6_ERRATUM_4.json) gives the three tokens with their sources, the check on the model's own tokenizer and the steps; the file list before it, [g1-plan-v6.5.8.sha256](g1-plan-v6.5.8.sha256), sha256 `b2bd820ada235dc7afe0b712778f278de2a2b360fa3d53b34d77bb36f3642a9f`, stays as it was published.
- The programs, each with its test: the fits ([g1_v6_fit_drivers.py](g1_v6_fit_drivers.py)), the screen ([g1_v6_screen_summary.py](g1_v6_screen_summary.py), [g1_v6_gate_and_price.py](g1_v6_gate_and_price.py)) and the verdict ([g1_v6_eval_stage2.py](g1_v6_eval_stage2.py)). The reader's changes: [states_f32_patch_spec.json](states_f32_patch_spec.json).
- The split: [split_v6.py](split_v6.py) and [its test](test_split_v6.py), listed in [seal-v6-scripts.sha256](seal-v6-scripts.sha256).
- One file in the plan's list isn't published: `G1_V6_OPS.json`, sha256 `9fff282cd939e3c09367479bd59bc51dd4e2ecd71f6273a9300014f4d238574a`. It says who runs each step, where and when, and holds our measured times. Every rule is in the published plan.
