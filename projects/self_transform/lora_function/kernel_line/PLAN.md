North-star link: [G4](../../README.md#g4-specialization) needs a LoRA that clearly beats cheap rivals. This asks whether one fixed line of PyTorch does the kernel-writing LoRA's job (row 11) well enough that we stop spending on it, before anything runs on Inkling.
Headroom check: by its author's count the LoRA gets 19 of 32 tasks right, and 19, 19 and 18 of them at least 1.05 times as fast as the given function. So a rival can lose by a wide margin, and the test can end either way.

# Is one line of PyTorch reason enough to drop the kernel-writing LoRA?

**On 2026-12-31 we shelved the GPU run before it started.** That is our own decision on spending: an adapter now has to show a lead in right answers before it gets GPU time, and [this one hasn't](../on_disk/RESULT.md). The rule below was never applied. The only speeds we have are the two on a CPU.

**Locked on 2026-12-31, before any speed was measured on a GPU.** The LoRA is [`Episte/inkling2-mini-kernel-nullspace`](https://huggingface.co/Episte/inkling2-mini-kernel-nullspace) at `c88bcd84`, [row 11](../QUICK.md#on-paper-four-of-the-six-are-out-2026-12-23) of our list. On paper we had dropped it, "unless the checker also measures speed".

## Why this comes first

- **The published lead shows nothing about skill.** Stock was cut off at 1,024 tokens on all 32 tasks, and on all 38 of a second set. No stock run with more room, solved examples or thinking off was published.
- **Being right is free.** Each task hands over a slow PyTorch function and asks for a faster one. Renaming that function passes the author's check on 32 of 32.
- **So only speed can justify the LoRA,** and the prompt allows "fused PyTorch". PyTorch has a one-line way to fuse a function: `kernel_fn = torch.compile(ref_fn)`.
- **The author's speeds are noisy.** Four tasks were timed at once on one GPU. In each run three pairs of unrelated tasks show the same times within 1%, and the averages by suite move by 22 to 48% between runs.

Already known, [on a Mac's CPU](check-cpu.txt): the line is right on 30 of 32. It misses `k05` and `k11`, which the LoRA misses in all three runs too. While trying the script there we also timed two tasks, `kb_l1_30` and `kb_l1_31`; the line was at least twice as fast on both.

## The test

The author's 32 public tasks, inputs, tolerances, five warm-up calls and median of 20 calls, on our AMD GPU. Each task runs alone in its own process, with empty compile caches. The given function is timed before and after, and the faster of the two counts against the line. A second round takes the tasks and the arms in the opposite order, on the same seeded inputs. [oneline.py](oneline.py) runs four arms:

| Arm | What it is | Must show, in each round |
| --- | --- | --- |
| copy | The given function, renamed | Right and timed on 32, at least 1.05x on at most 1 |
| **line** | `torch.compile` of it | A usable record on 32. An error or a wrong result counts as a miss |
| wrong | Every output shifted | Caught by its numbers on 32, not by an error |
| slow | The function run twice | Right and timed on 32, at least 1.05x on 0 |

**One broken rule makes the run void,** and so does a missing, repeated or unusable record, a task list other than the 32 pinned ones, or a stored ratio that the raw times don't give. A small matrix product and a compile of a made-up function have to work on the GPU first. Both did on 31 December, with PyTorch 2.12.1 for ROCm 7.2 on the Radeon 8060S. No model is loaded. It should take about 15 minutes. It stops at 40, even inside a task, and a cut run is void too. So is a record that didn't come from the GPU. All records are published, failures included.

## The rule

**This decides our spending, not which of the two is better.** The LoRA was timed on an H200 with four tasks at once, the line runs alone on our AMD GPU, and no machine has timed both. A task counts if the line is right and at least 1.05 times as fast in both rounds, on unrounded times, after warm-up. Tasks where the copy looked that fast in either round are left out.

| Tasks that count | What we do |
| --- | --- |
| **14 or more** | A cheap rival does this job well enough here that we spend nothing more on row 11. That isn't a measured lead, and it doesn't say that the line replaces the LoRA |
| 13 or fewer, but 14 or more tasks were fast in at least one round | Unstable, so inconclusive |
| 13 or fewer | Inconclusive. Stock with room, thinking and solved examples would be the next rival. That runs on Inkling, so it needs the owner's go and a price first |

[verdict.py](verdict.py) applies both tables. Its 39 tests cover broken, missing and noisy records, and the two false stops our reviewer found.

**Compiling is reported beside the count.** Making the wrapper and the first call are timed together, on inputs that are ready. For each task we give that time and how many whole calls it takes to earn it back, or "never".

## What it can't show

- Which is faster, the line or the LoRA's kernels. Those weren't published, so we can't time them.
- Work that calls a function only a few times. There compiling may cost more than it saves.
- 32 tasks from one author. It says nothing about larger kernels, or about the 38 tasks of the second set (KernelBench, a public dataset we don't hold). There 33 were right by the author's count, and only 11 of those at least 1.05 times as fast.

Files: [run.sh](run.sh), [probe.py](probe.py), and [the digests](pinned.sha256) of everything the run reads. The tasks are the author's: [two sets](https://huggingface.co/datasets/Episte/inkling2-kernel-eval), and `ft-inkling/data/kernelbench_eval_12.json` in [the author's code](https://github.com/Epistetechnician/halo/tree/work).
