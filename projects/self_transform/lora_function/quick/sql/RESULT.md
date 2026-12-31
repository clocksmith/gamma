# Result: the SQL LoRA goes to round 2

**Round 2 has since [dropped it](RESULT2.md).**

**Keep, for round 2.** The LoRA writes 109 of 128 queries that return the right rows. Stock Inkling with three examples writes 97. [The rule](PLAN.md), fixed beforehand, asks for at least 12 more and at most a 1 in 20 chance that a coin toss does as well. The lead is exactly 12, and the chance is 0.6 in 100.

This is not yet a skill for [G4](../../../README.md#replace-one-specialist). Nothing has been put into the weights, and stock has not had its best try.

| Arm | Examples | Right of 128 | Right, loosely | Tokens written | Seconds |
| --- | --- | ---: | ---: | ---: | ---: |
| `stock` | none | 92 | 110 | 37,910 | 7,306 |
| `few` | three | 97 | 111 | 38,199 | 7,629 |
| `lora` | none | **109** | 115 | 4,160 | 1,212 |

**Most of the lead is the form of the result.** "Loosely" forgives extra columns, repeated rows and their order. It decides nothing here, as the plan says. Counted that way the LoRA leads `few` by 4, and a coin toss does as well 21 times in 100. So this round does not show that the LoRA understands the questions better. It shows that the LoRA returns what the key wants more often.

| The LoRA against | Won | Lost | Won, loosely | Lost, loosely |
| --- | ---: | ---: | ---: | ---: |
| `stock` | 23 | 6 | 11 | 6 |
| `few` | 16 | 4 | 9 | 5 |

**It is also much cheaper.** It writes 33 tokens a question, against 298 for `few`. Effort "none" did not stop stock from thinking: both stock arms thought before all 128 answers, and the LoRA never did. The plan had expected that no arm would think at length. The rule was left as it was, and the cost is reported here instead.

**What [round 2](ROUND2.md) has to answer.** Can stock learn the form from better examples, or from being told the rules of the key? If it can, the LoRA's remaining gain is its cost.

**Checks.** [The answer files](ANSWERS.sha256) were hashed and pushed before any was marked, in commit efd0095c5. All arms ran with [the published files](PINS.sha256) and were marked with [the published grader](GRADER.sha256). The author's own mark gives the same three totals.

**Limits.** Spider has been public since 2018, so every arm may have seen these questions. They cover 19 databases, and questions on the same one are not independent. The seconds come from a computer that was busy with other work.
