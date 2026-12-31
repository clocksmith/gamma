North-star link: [G4, replace one specialist](../../README.md#replace-one-specialist) needs a useful skill that no cheaper help gives stock Inkling. A second attempt is such a help, and it works on whole shaders.
Headroom check: 11 shaders had failed. Up to 6 are mended here, so a LoRA would have little left to win.

# Result: a second attempt mends 4 to 6 of 11 failed shaders, and it doesn't show which kind is better

**Told what failed, Inkling mended 4 of its 11 failed shaders. Starting afresh twice, side by side, mended 6.** By [the rule](PLAN.md#the-rule), fixed beforehand, both are enough, and a lead of 2 is **no difference that shows**. The rule asks for 3.

| Way | Attempt | Asked | Right | Compiles | Tokens written | Tokens read |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| `told` | first, with the message | 11 | **4** | 4 | 22,956 | 29,370 |
| | second, with the next message | 7 | 0 | 2 | 17,390 | 19,096 |
| `branches` | one fresh start | 11 | **6** | 7 | 34,919 | 20,012 |
| | the other fresh start | 11 | 3 | 4 | 36,606 | 20,012 |

**All repairs are among the same six shaders.** One fresh start mended all six, the other three of them, and `told` four. The second message mended none. Five shaders stayed wrong in every way.

**It mends what doesn't compile, and not what was cut.** Seven of the 11 had failed because they didn't compile: the fresh starts mended 6 of them and `told` 4. The other four had run out of length the first time. No attempt mended any of these, and here the thought had even less room.

**The two fresh starts differ only by chance, and got 6 and 3.** That is a wider gap than the one between the two ways. So the message may be worth nothing, or something: 11 shaders can't tell.

## What follows

1. **No LoRA is planned for whole shaders.** [The first test](../programs/RESULT.md) allows it only if neither way mends 4. With one more attempt stock gets 24 to 27 of these 32 right instead of 21: 25 with the message, and 24 or 27 with a fresh start.
2. **Branches aren't built for this.** They need a second lane. They wrote 77% more tokens and read 17% fewer, for a lead that could be luck.
3. **The message stays the plain choice.** A second round of it mended 0 of 7 here. Four of those seven had been cut in the first test.
4. **G4 stays at zero qualified skills.** This test says nothing about the goal itself. It only decides that whole shaders aren't the skill to train.

## Checks

- The hashes of [all four sets of answers](ANSWERS.sha256) were pushed before any of them was marked. The first three were pushed before the small test looked at them, in commit fb2ca1e78, and the last in 6416e68ce.
- Marking all 40 answers a second time gave the same marks.
- A reviewer from another model family recounted every number from the table of attempts. Its corrections are in.
- [rule.py](rule.py) compared the model, code, questions and limits of the four with the plan and with each other, and then applied the rule.
- One of the 40 answers passed the small test and is wrong on the other cases. It came in the last attempt, so nothing followed from it.

## Limits

- 11 shaders, one draw for each fresh start, and one temperature.
- They were picked because Inkling had failed them. Another try at such questions does better by chance alone, so this says how much a retry mends, not what makes it work.
- Thoughts stopped at 3,000 tokens and answers at 1,000. The fresh starts had 12 of 22 thoughts and 5 of 22 answers cut, `told` 6 of 18 thoughts and 6 of 18 answers. So the limit may have cost the fresh starts more, as the plan expected. In the first test a thought could pass 5,000. More room might mend some of the four that were cut, and that wasn't tried.
- The small test needs a machine that can run the shader and one case with a known result. Without them there is no message and no way to pick a branch.
- The plan's author knew which shaders had failed.
