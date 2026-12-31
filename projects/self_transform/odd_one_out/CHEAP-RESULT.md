North-star link: [G4, replace one specialist](../README.md#replace-one-specialist) needs a skill that cheaper help doesn't give stock Inkling.
Headroom check: this was the check of cheaper help. A thought gets 219 of 236 and an answer at once 191.

# Result: solved puzzles in the prompt don't replace the thought

**The best cheap help gets 199 of 236 puzzles right, and the thought 219.** By [the plan's rule](CHEAP.md), 204 or fewer means room: a LoRA that answers at once may be tried.

| Way | Right, of 236 | Tokens written for each puzzle | Tokens in the prompt |
| --- | ---: | ---: | ---: |
| Answer at once (`once`) | 195 | 2 | 51 |
| Eight solved puzzles first (`shown`) | 198 | 2 | 399 |
| Name the category first (`told`) | 175 | 14 | 66 |
| Both (`named`) | 199 | 6 | 572 |
| *A thought, [measured before](RESULT.md)* | *219* | *106 of thought* | |

- **The help is small.** Eight solved puzzles add 3 to 4 right answers of the 24 that the thought adds. Beside `named`, the thought alone is right on 26 puzzles and `named` alone on 6.
- **Naming the category without solved examples makes it worse.** 30 of those answers never stopped and were cut at 48 tokens, though 2 of them still count as right. Had all 30 come out right, `told` would have 203, so the verdict would stand.
- **Spelling puzzles are not part of this room.** With a thought Inkling gets 16 of 30 right, and at once also 16.

## Checks and limits

- [The hashes of the answers](CHEAP.sha256) were pushed before any was marked, in commit 009792788. [cheap.py](cheap.py) marks them and applies the rule, unchanged since the plan.
- The puzzles were asked before, so this is development. It claims nothing about new puzzles.
- The thought was read by another worker, as the likeliest of the five words. `once` is 4 better here than the same worker's answer at once.

## Next

[A LoRA that answers at once](lora/PLAN.md), trained on new puzzles. [It got 204](lora/RESULT.md), too few.
