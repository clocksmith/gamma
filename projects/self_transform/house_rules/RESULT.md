North-star link: [G4, replace one specialist](../GOALS.md#replace-one-specialist) needs a skill that cheaper help doesn't give stock Inkling.
Headroom check: measured below. At once, the best prompt gets 13 of 32 right.

# A shop's rulebook: first results

**No prompt does it at once. The best gets 13 of 32 messages right, and [the plan](PLAN.md#step-1-does-a-prompt-do-it-at-once) closes the test only at 30 or more. So one LoRA is trained.** But a program does it: when Inkling only writes down the facts and code applies the rules, 29 of 32 are right.

| Arm | In the prompt | Right of 32 | Wrong action | Wrong fee | Wrong signature | Tokens written |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| `rules_shown` | the whole rulebook and 12 solved messages | **13** | 12 | 6 | 11 | 846 |
| `short_shown` | the short rules and 12 solved messages | **13** | 13 | 7 | 15 | 849 |
| `rules` | the whole rulebook | 9 | 21 | 6 | 13 | 835 |
| `short` | the short rules | 7 | 19 | 10 | 15 | 847 |
| `facts` | how to write down nine facts, and 12 solved messages. Code decides | **29** | 1 | 2 | 1 | 1,989 |

One answer can be wrong in several ways. Two answers of `short` held no decision that the judge could read.

**What this says.** Inkling reads the messages well: nine facts at once, all right or harmless in 29 of 32. What it can't do at once is apply 14 rules to them.

**What it means for the LoRA.** It has to learn to apply the rules without a thought. `facts` stays its strongest rival, as [our reviewer said](PLAN.md#step-1-does-a-prompt-do-it-at-once) before anything was asked. If the LoRA is no better than that, it can only claim that nobody has to write the rules as a program, and that it reads and writes less.

**This is close to the kind of LoRA that [the second audit](../lora_function/AUDIT-2.md) stops.** The rules are new to the model, but the prompt holds them, and still it fails at once. So part of the work is a thought. Step 2 shows how much of it: stock answers the same 32 with a thought.

## Checks

- [The answers' hashes](ANSWERS.sha256) were pushed before any was marked, and the files are the same on both computers.
- [read.py](read.py) applied the rule. It was fixed before anything was asked, and it checked the prompts, efforts and model of every arm against [the published hashes](MADE.sha256).
- No answer was cut short.

## Next

Training runs since 2026-12-26, 16:54 ET. A first start at 16:33 stopped itself after 13 of 253 updates. [Step 2](PLAN.md#step-2-the-bar) ran beside it, and the engine wants 32 GB free at every update. So the two run one after the other: the training, the LoRA's first 32 answers, then stock with a thought. Nothing of the stopped runs was marked.

**Which arms go on, said before the LoRA or the bar is read.** Two prompts are level at 13. If the LoRA isn't closed after 32, `short_shown` is the prompt at once that is asked the other 96 messages, because it reads less. If the two arms with a thought are level too, `short_shown_thinks` goes on, for the same reason.

**How the LoRA's answers are checked, said before any is read.** [decide.py](decide.py) checks the runs against each other and applies [step 3's rule](PLAN.md#step-3-one-lora), so nothing is chosen by hand.

- Every run has to hold exactly its planned arms, with the model and runner of step 1. The LoRA has to be the trained one. Its hash is published beside the hashes of its answers.
- `short` and `rules` are asked again in the LoRA's first run. Their answers have to come out as in step 1 in every field but the time taken. If one differs, the runs can't be compared, and nothing is marked until we know why.
- The arm with a thought that goes on is the better of the two on the first 32, and the script refuses another one later.
- After 128 messages, "clearly ahead" is counted on the messages that only one of the two got right, the LoRA or `short_shown`. The LoRA needs 8 more of them than `short_shown` has, and a lead that a coin toss gives at most 1 time in 20. So 13 against 5 passes, and 14 against 6 doesn't.
- In steps 2 and 3 the round for the bar holds two arms that count for nothing: the LoRA for SQL, and stock without the rules. The runner refuses a round of two arms. Our reviewer found that before anything ran.
