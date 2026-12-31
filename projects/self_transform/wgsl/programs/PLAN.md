North-star link: [G4, replace one specialist](../../README.md#replace-one-specialist) needs a useful skill that a prompt can't give stock Inkling. This finds out, before any LoRA exists, whether writing whole compute shaders is one, and what kind of help is missing.
Headroom check: unknown, and that is the question. On [single functions](../RESULT.md) thinking with a page of notes repaired 18 of 24. Whole shaders have never been asked for. Doppler runs on hundreds of them.

# Can stock Inkling write whole compute shaders?

**Published before any graded answer exists.** Stock Inkling writes 32 shaders with a strong prompt: [a page of WGSL notes](notes.txt), one solved task, and a free thought at effort 0.2. Then its mistakes are sorted by kind.

Prompt, thought and answer share 8,192 tokens, and an answer may take 1,000. That leaves every thought at least 5,000. The longest of the good shaders shown takes 662. Decoding is greedy, on Jupiter's processor, with the engine of the [last test](../prompts/PLAN.md).

**The tasks.** Two separate agents wrote 24 each under [one contract](CONTRACT.md): [numbers and images](numeric.mjs), and [sorting, text, graphs and grids](structure.mjs). They knew neither the model nor its mistakes. Each task has a reference in JavaScript, a good shader, three wrong ones, and at least four sets of inputs. The [runner](run.mjs) passes every good shader and fails every wrong one. Both authors wrote a task called `unpack_delta_blocks`, and one of the two is left out.

A [draw by hash](draw.mjs) takes 16 questions from each author. The other 15 tasks serve as solved examples. Each question gets the one that shares the most rare words with it. Three would triple the prompt. Eight of those 15 are also the practice run, which is marked only to see that the marking works.

## The rule

A miss is **cut** if its thought or answer hit a limit, **broken** if it doesn't compile, and **wrong** if it compiles and gives a wrong result.

| Result | Means | What may follow |
| --- | --- | --- |
| at least 26 of 32 right | **Dropped** as a skill that needs teaching. A prompt with a thought is enough | The next skill. Whether a LoRA could save the thought isn't measured here |
| at least 8 misses cut | The window is the limit | Nothing from this test |
| 23 to 25 right | Too little room | The next skill |
| at most 22 right, at least 6 misses broken | **A skill to teach.** Our [last shader LoRA](../lora/RESULT.md) learned what compiles, not what is right | First the compiler's message goes back to Inkling once, for each broken miss. A LoRA is planned only if that isn't enough |
| at most 22 right, at least 8 misses wrong | **Mistakes of reasoning.** Our earlier LoRA didn't mend those | Perhaps a test of its own: one long thought against several answers and a check that picks one, at the same cost. One greedy answer can't show whether several would differ |
| at most 22 right, neither | Too mixed | Nothing from this test |

The two kinds of room can both hold. The table is read from the top, and the numbers are our judgement: a LoRA that repairs a third of 10 misses would lead by 3, too few to show on 32 questions.

**A sorting test claims nothing.** It has no rival model and no LoRA. Whatever follows gets its own plan and new tasks.

**Changed after the practice run, before the first of the 32 questions was asked (2026-12-25).** The window was 5,120 tokens, which left a thought about 2,100 to 3,700. In the practice run 3 of 8 thoughts filled it, two of them on shaders that then failed. At that rate this test would mostly have measured the window. It is now 8,192, the most that the engine can hold, with 8 questions side by side instead of 12. The questions, the prompt, the rule and its numbers are the same. The practice run marked 5 of 8 right.

## The order

1. The practice run, then the 32 questions, by our estimate in three to four hours. It waits for shader repair's second block and for the locked [smaller-Inkling test](../../compact/PLAN.md), which come first.
2. The hashes of the answers are pushed. Then run.mjs marks them on Mars, and [sort.py](sort.py) applies the rule.

[MADE.sha256](MADE.sha256) names the questions, the code and the engine, and [run.sh](run.sh) checks it before it starts. It also names `practice.jsonl` and `practice_hard.jsonl`, old texts on which every run first compares this engine with the pinned one.

## Limits

- The authors are agents of one model family, and so is the builder, who has read four of the tasks and all the names. The notes were written after that. They state general WGSL rules.
- The good shaders are published here, so these tasks can't serve a blind test later, and they may not be used for training.
- The runner can't see whether a shader shares its work the way a task asks. It only checks the results. An invocation that takes over 100,000 loop steps, or over 2,048 rounds of a loop with a barrier, counts as wrong.
- Answers at once are not tried. On single functions they have got fewer right than a free thought each time so far.
- One wording, one page of notes, one example and one effort level are tried. Effort 0.9 costs about twice the thought and got the same number right on single functions without notes. "Room" doesn't show that no prompt could do it.
