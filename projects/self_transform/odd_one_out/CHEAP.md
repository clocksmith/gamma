North-star link: [G4, replace one specialist](../README.md#replace-one-specialist) needs a skill that cheaper help doesn't give stock Inkling. Odd-one-out is on the owner's shortlist.
Headroom check: [measured](RESULT.md). A thought gets 219 of 236 puzzles right and an answer at once 191. The room is in cost: the thought takes 106 tokens on average.

# Do solved puzzles in the prompt replace the thought?

**Published before any of these answers exists.** The [weak-spot audit](../weak_spots/PLAN.md) says that cheap help comes before any LoRA. Here stock Inkling answers the same 236 puzzles at once, in four ways:

| Way | Eight solved puzzles first | What it writes |
| --- | --- | --- |
| `once` | no | the word |
| `shown` | yes | the word |
| `told` | no | the category in a few words, then the word |
| `named` | yes, with their categories | the category in a few words, then the word |

Naming the category is a very short thought, and the shortlist asks for it anyway. Puzzles of set C are shown solved puzzles of set D, and D puzzles of C. A hash draws them: two easy, three medium, three hard. The prompt names effort 0.2, as in the first run, but the answer is opened, so no thought can begin. An answer has at most 48 tokens.

## The rule

The best of `shown`, `told` and `named` counts, of 236:

| Right | Means | What follows |
| ---: | --- | --- |
| 215 or more | **Enough.** At most 4 behind the thought | No LoRA for this. The prompt gives the skill |
| 205 to 214 | Too little room to show | Nothing now |
| 204 or fewer | **Room.** More than half of the thought's gain is still missing | A LoRA that answers at once as well as the thought may be planned, with new puzzles |

An answer counts if it names exactly one of the five words. What stands after the last colon decides, and if no word stands there, the whole answer does. [cheap.py](cheap.py) asks, marks and applies the rule. The hashes of the answers are pushed before they are marked. [CHEAP-MADE.sha256](CHEAP-MADE.sha256) names the engine, the questions and the solved puzzles.

## Limits

- The puzzles were asked before, so this is development. It picks the next step and claims nothing.
- The solved puzzles make a prompt longer. They are read once for each way and set, and the result gives the prompts' length.
- Taking the best of three ways favours "enough" a little.
- The thought was stopped at 400 tokens. Of its 17 misses, 9 were cut there, so a longer thought may get more than 219.
- `once` isn't quite the earlier answer at once. That one was read as the likeliest of the five words, and here Inkling writes freely.
