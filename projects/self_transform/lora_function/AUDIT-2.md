# Second regime audit for G4: small LoRAs that do at once what stock already can

**Stop training or testing LoRAs that replace a thought or a few solved examples.** SQL, odd-one-out and verse have all missed since the [first audit](AUDIT.md). The next G4 test must teach something the model doesn't know.

| Skill | The LoRA | Stock's best rival | What beat it |
| --- | ---: | ---: | --- |
| [Characters, #4](AUDIT.md) | 61 of 240 | 199 | A thought |
| [Ledgers, #7](AUDIT.md) | 30 of 40 | 40 | A thought |
| [State tracking, #3](state/examples/RESULT.md) | its file saves steps | 89% of that saving | Three solved examples |
| [SQL, for skill](quick/sql/RESULT2.md) | 109 of 128 | 104 | Three looked-up examples, too close to call |
| [SQL, for cost](quick/sql/cost/RESULT.md) | 52 of 64 | 52 | Three fixed examples at the same price |
| [Odd-one-out](../odd_one_out/lora/RESULT.md), trained here | 204 of 236 | 219 | A thought |
| [Rhyming verse](../verse/lora/RESULT.md), trained here | 2 of 24 | 14 of 23 | A thought |
| [Shader repair](../wgsl/prompts/RESULT.md), not trained | | 59 of 64 | A thought, and solved repairs came within the rule's 8 |
| [A shop's rulebook](../house_rules/RESULT.md), trained here after this audit | 9 of 32 | 31 | A thought. A program got 29 |

**The pattern.** In every row but the last, stock already had the knowledge. It needed a thought or a pattern to follow. A prompt gives the pattern almost for free. A small LoRA didn't replace the thought in one step. In the last row the rules were newly invented, and that changed nothing: the prompt carried them, and the work was still in the thought.

**What the misses don't show.** They say nothing about larger adapters, longer training or training on whole thoughts. Several sets are small, and some rivals won by a few answers.

## What a next target needs

1. **Knowledge that stock lacks**, so a thought alone can't supply it.
2. **Too much of it to fit a few solved cases**, so that the prompt must carry the whole text.
3. **Answers that code can mark**, and training cases without limit.
4. **All cheap rivals first**, at once and on the same questions: the full text, a short text, both with solved cases, and code that does the work once the model has read the message.

[A shop's rulebook](../house_rules/PLAN.md) is the first target of this kind. Its own first step can close it: if any prompt gets 30 of 32 at once, no LoRA is trained. [None did](../house_rules/RESULT.md): the best got 13.

**It missed too, on 2026-12-27.** Its LoRA got 9 of 32 at once, without the rules in its prompt. Stock with the short rules and a thought got 31, and a program that Inkling only feeds the facts got 29. G4 in its present form has no target left that we know of. So the goal itself goes to the owner, not another LoRA.
