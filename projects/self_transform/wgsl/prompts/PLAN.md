North-star link: [G4, replace one specialist](../../README.md#replace-one-specialist) needs a skill that a prompt can't give stock Inkling. The ready-made LoRAs that got furthest here did no better than a prompt or a thought, or not clearly, [the SQL one](../../lora_function/quick/sql/RESULT2.md) last. So this time the prompt is tried first, and nothing is trained until it has failed.
Headroom check: on [48 shader repairs](../sealed/RESULT.md) stock got 44 right after a thought of about 750 tokens and 27 at once. Solved examples and a short thought were never tried there.

# Can a prompt close the gap in shader repair?

**Published before any answer exists.** Stock Inkling repairs the same broken WGSL functions in four ways.

| Arm | Sees three solved repairs | Thinks |
| --- | --- | --- |
| `once` | no | no, its answer is opened for it |
| `shown` | yes | no, its answer is opened for it |
| `brief` | yes, each with its fault named in a sentence or two | at most 160 tokens. It is asked to say in one or two sentences what is wrong |
| `think` | no | freely, as in the earlier tests |

All four use thinking effort 0.2 and the earlier tests' wording. Decoding is greedy, on Jupiter's processor, with round 2's engine. An answer may take 400 tokens. The arms take turns every 12 questions, in one process.

**The questions.** 64 of the 161 helpers in the [logic bank](../logic_bank/README.md), drawn by a hash, with one broken version each. All 64 compile and give wrong values. A separate agent wrote them, and Inkling has never been asked them. The sealed shader tasks stay closed.

**The solved repairs** come from the other 97 helpers and from the [older bank](../repairs/), only from versions that compile and are at most 1,100 characters long with their answer and the note on their fault. For each question the lookup takes the three closest, of three different helpers, by shared words in the task and shared pieces of code. It doesn't see the answer or the kind of fault. In a trial on the bank itself, one of the three had the same kind of fault 17% of the time, against 9% by chance. So the lookup helps a little, not a lot. The longest prompt has 1,605 tokens, and 20 of the model's 24 blocks see only the latest 1,024. So the closest repair stands last, next to the question.

## The rule

The questions come in two blocks of 32. `once`, `shown` and `brief` are the cheap arms.

| After | What `think` does | Next |
| --- | --- | --- |
| 32 | leads every cheap arm by at least 10, and a coin toss does as well at most 1 time in 100 | **Room** |
| 32 | trails a cheap arm by 2 or more | **No room** |
| 32 | anything else | Block 2 |
| 64 | leads every cheap arm by at least 8, and a coin toss does as well at most 1 time in 20 | **Room** |
| 64 | anything else | **No room** |

**Room** means that a LoRA is trained on helpers that are not questions here. It then has to beat the best cheap arm, and match thinking, on new tasks.

**No room** means that on repairs like these a LoRA has too little left to gain in right answers over a prompt. Then none is trained for that. It could still save what the prompt costs. So the result shows for every arm the tokens written and read, and names that cost, but no training follows from it without a new plan.

What luck does ([read.py](read.py) `--chance`). The three cheap arms are equally good here and share most of their luck:

| Thinking would get, of 100 | Each cheap arm would get | Room | No room |
| ---: | ---: | ---: | ---: |
| 92 | 67 | 96% | 4% |
| 92 | 72 | 83% | 17% |
| 92 | 77 | 54% | 46% |
| 92 | 82 | 16% | 84% |
| 92 | 87 | 1% | 99% |
| 70 | 45 | 91% | 9% |
| 70 | 50 | 77% | 23% |
| 70 | 55 | 49% | 51% |
| 70 | 60 | 19% | 81% |

So a gap of 25 points is found and one of 15 is missed half the time. On the 48 earlier tasks the gap was 35 points.

## The order

1. A practice run answers 8 other helpers from the bank. It is marked only to see that the marking works.
2. Block 1 runs, by our estimate in two to three hours. The rule doesn't use seconds. The hashes of its answers are pushed. Then [grade.mjs](grade.mjs) marks them on Mars and [read.py](read.py) applies the rule.
3. Block 2 follows if the rule asks for it.

[MADE.sha256](MADE.sha256) names the drawn files, the code and the engine, and is the list that [run.sh](run.sh) checks on Jupiter before it starts. [grade.mjs](grade.mjs) runs each answer on at least 128 inputs, the ones the bank was checked with. It passes all 161 correct helpers and fails all 503 broken versions. An answer that takes more than 5,000 loop steps on an input is wrong there.

## Limits

- `think` sees no solved repairs, as in the earlier tests. Thinking with them might do better still.
- One wording, one lookup, three examples and one cap on the thought are tried. "Room" doesn't show that no prompt could do it.
- The bank was written by the same kind of model on the same account, and the author of this plan can read it. These are development questions, and the 64 can't be used for training or for a blind test afterwards.
- Thinking at effort 0.9 isn't run. It is dearer, and on the first 24 tasks it got the same number right without notes.
- A reviewer from another model family read the first draft. The check for endless loops, the later stop without room, the second half of the table of chances and the narrower meaning of "no room" come from that review.
