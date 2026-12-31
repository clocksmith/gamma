North-star link: [G4, replace one specialist](../../README.md#replace-one-specialist) needs a skill that a prompt can't give stock Inkling. On these 64 questions shader repair falls one short of the lead we ask for before training.

# Result: too little room in right answers for a shader-repair LoRA, by one question

**Three solved repairs in the prompt bring stock Inkling, answering at once, to 52 of 64 right. A free thought gets 59.** [The rule](PLAN.md), fixed beforehand, asks for a lead of 8 over every cheap arm, and thinking leads this one by 7. So no LoRA is trained for shader repair. G4 stays at zero qualified skills.

| Arm | Right of 64 | Doesn't compile | Compiles, wrong values | Tokens written | Tokens read | Seconds |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `once`: at once, no examples | 45 | 7 | 12 | 7,602 | 13,581 | 1,311 |
| **`shown`**: at once, three solved repairs | **52** | 6 | 6 | 7,403 | 65,956 | 4,091 |
| `brief`: three solved repairs, thought of at most 160 tokens | 46 | 6 | 12 | 11,428 | 78,775 | 5,460 |
| **`think`**: free thought, no examples | **59** | 2 | 3 | 56,956 | 13,581 | 7,866 |

Written tokens include the thought. The seconds decide nothing. They come from Jupiter's processor, where each solved repair costs time to read: about 19 tokens a second.

| Thinking against | Won | Lost | Lead | A coin toss does as well |
| --- | ---: | ---: | ---: | ---: |
| `once` | 14 | 0 | 14 | under 0.1 in 100 |
| **`shown`** | 8 | 1 | **7** | **2 in 100** |
| `brief` | 13 | 0 | 13 | under 0.1 in 100 |

**A miss by one is still a miss.** The rule was public before any answer existed. It required a lead of 8 before training, and 7 falls one short. Thinking is probably better than the best prompt, as the coin toss column says. So this is no proof that a LoRA couldn't gain. About 7 answers in 64 are left to gain at thinking's level, and we chose beforehand not to train for so few.

**What each way costs.** `shown` reads 5 times as many tokens as `think` and writes about an eighth as many. A LoRA that answers at once without examples could save both costs. That was not tested, and by the plan no training follows from it without a new plan.

## What else it shows

We had not planned these comparisons, and luck could explain each of them.

- **This prompt for a short thought trailed the one without a thought,** 46 against 52, with the same three repairs. It won 1 question and lost 7. Seven of its 64 thoughts hit the cap of 160 tokens.
- **The solved repairs came out ahead of none** for an answer at once. `shown` won 9 questions from `once` and lost 2.
- `once` got 70% here and 56% on [the 48 earlier tasks](../sealed/RESULT.md). Thinking got 92% both times. Easier questions or luck can be behind the smaller gap.

## Checks

- The answers of [block 1](ANSWERS-1.sha256) and [block 2](ANSWERS-2.sha256) were hashed and pushed before their block was marked, in commits d19cc51d0 and 8a69e57cf. After 32 questions the count was 19, 26, 22 and 29, and the rule asked for block 2.
- [read.py](read.py) and [grade.mjs](grade.mjs) are unchanged since before the first answer. read.py checked that both blocks ran as planned, with the same weights and code.
- Marking all 256 answers a second time gave the same marks.

**Limits.** With three equally good cheap arms, [the plan's table](PLAN.md#the-rule) says that a true gap of 15 points is missed about half the time and one of 10 points 84 times in 100. The gap here is 11 points, and the true one may be wider or narrower. Thinking saw no solved repairs, and might do better with them. Three of its 64 answers were cut short, in the thought or in the answer, and one of those was still right. One wording, one lookup and three examples were tried. The questions were written by an agent, and one broken version was drawn for each function. They can't be used again for training or for a blind test.
