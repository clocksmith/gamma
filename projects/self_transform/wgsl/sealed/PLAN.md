North-star link: [G4, replace one specialist](../../GOALS.md#replace-one-specialist) needs a skill that examples in the prompt do not already solve. The [first WGSL LoRA](../lora/RESULT.md) learned syntax and not logic. This measures whether logic repair leaves something worth learning.
Headroom check: room exists only if thinking solves at least 8 more of 48 than answering at once does, and answering at once solves 32 or fewer.

# Is there room in WGSL logic repair?

A separate agent wrote 48 new repair tasks: 36 logic faults that compile and give wrong values, 6 syntax faults and 6 with both. It read the old tasks and training helpers to avoid repeating them. The session building the method has not seen the names, specs or code. [These hashes](TASKS.sha256) register the set, which stays private until its last use.

Before any new training, stock Inkling answers all 48 four ways: at once and after thinking at level 0.2, each with and without [the notes](../notes.txt). The worker, decoding and limits are the ones used on the [old tasks](../RESULT.md).

**Rule.** If there is room, train a new edit on logic faults. If not, WGSL repair stops and the next shortlisted skill takes its place.

[tally.py](tally.py) prints totals and never a task. Per-task grades go to a private file. Answers are hashed and pushed before grading.

**Change before any answer, 2026-12-20.** The first launch stopped while preparing prompts: one was 570 tokens with the notes, and the worker allows 560. The error printed that task's name to the builder. The author replaced it with a new task of the same kind and left the other 47 as they were. The hashes here are the new ones. The rule did not change.

**Limits.** The author and the builder are the same kind of model on the same account, so this is separation by procedure and not by access. The author's own check covered the specs, and nobody else has read them. Thinking at 0.9 is slower and scored highest on the old tasks, so it must join before any claim about quality. The set is used for stock now and once more for a trained edit. It is never used to choose one.
