North-star link: [G4, replace one specialist](../../README.md#replace-one-specialist) starts from a LoRA that does what cheaper help can't.
Headroom check: [measured](../CHEAP-RESULT.md). A thought gets 219 of 236 puzzles right, and the best prompt without one 199.

# Result: the LoRA doesn't replace the thought

**The LoRA gets 204 of 236 puzzles right at once. The thought gets 219.** By [the rule](PLAN.md), 204 or fewer closes this. One more right answer would have allowed a second LoRA. We keep the line where it was.

| Way, all at once | Right | Easy, of 80 | Medium, of 79 | Hard, of 77 | Tokens written for each puzzle |
| --- | ---: | ---: | ---: | ---: | ---: |
| Stock | 195 | 78 | 68 | 49 | 2 |
| Eight fixed solved puzzles | 195 | 77 | 67 | 51 | 2 |
| Eight looked-up solved puzzles | 177 | 76 | 60 | 41 | 3 |
| **The LoRA** | **204** | 79 | 72 | 53 | 2 |
| *A thought, [measured before](../RESULT.md)* | *219* | *77* | *73* | *69* | *106 of thought* |

- **It learned something, but little.** Against stock it repairs 17 puzzles and spoils 8. A coin does as well about 1 time in 19, so even this lead isn't shown.
- **The hard puzzles are where it fails.** There the thought gets 69 and the LoRA 53.
- On the 175 puzzles whose category no training puzzle names in the same words, stock has 138, the LoRA 145 and the thought 158. We looked at this afterwards. Categories can also match in other words.
- **Looked-up puzzles did harm,** 18 fewer than stock. Perhaps puzzles that look alike often follow another rule. We haven't checked.
- **Training looked better than the test.** The loss on 48 puzzles held back fell from 1.04 to 0.24. All 15 known facts stayed right.

## What it means

One small LoRA, 254 puzzles and an answer at once don't buy what a thought of 106 tokens buys. This doesn't show that no LoRA could. More puzzles, or a LoRA that shortens the thought and doesn't skip it, stay untested. We don't try them now: [verse](../../verse/RESULT.md) has far more room.

## Checks and limits

- Pushed before anything was marked: [what was asked, with the LoRA and the runner](ASK.sha256) in commit 349906bdd, and [the answers](ANSWERS.sha256) in commit 33d86bdb9. [read.py](read.py) applies the rule. Stock's 195 is the same as in the earlier run.
- The 236 puzzles were asked before, so this is a screen. It claims nothing about new puzzles.
- One training run, one setting, one seed. [Its log](evidence/training.jsonl) is here.
