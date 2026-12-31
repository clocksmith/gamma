North-star link: [G4, replace one specialist](../README.md#replace-one-specialist) needs a skill that cheaper help doesn't give stock Inkling. A shop's own rulebook is knowledge that no model has.
Headroom check: in an [earlier test](../inkling_warp_v15/step1/RESULT.md) with invented rules, stock had the whole rulebook in its prompt and got 107 of 128 right at once. A shortened one got 88.

# Can Inkling hold a shop's rulebook in its weights?

**Published before anything is asked, and changed once after an independent review, still before anything was asked.** One message comes in about one return. The answer is one small JSON object that follows from the shop's [14 rules](RULES.md) alone.

**Why this kind of skill.** Our last two LoRAs, for [odd-one-out](../odd_one_out/lora/RESULT.md) and [verse](../verse/lora/RESULT.md), had to do at once what stock does with a thought. Both missed. There the knowledge was already in the model and the work was in the thought. Here the knowledge is missing. A few solved cases can't show all of it, and code can mark every answer and write as many training cases as we need.

**What others found.** [Cortex](https://arxiv.org/abs/2610.20399) moved the documentation of 15 packages into a 14B model at once. A LoRA trained on the same data kept about half of what the text in the prompt gave, and the best method 66 to 74%. A rulebook is narrower than documentation, but this is a warning.

## Who wrote what

- **An independent author** (Codex) wrote the rulebook, a short version of 242 words, the judge and the messages from [orders](ORDERS.md) that don't mention what we expect. The messages come in two sets of wordings, A and B, without a common sentence pattern.
- **A second judge**, [judge2.py](judge2.py), was written from the rulebook and the [list of facts](SCHEMA.md) alone. The two agree on 100,000 drawn cases.
- **Prompts and training see only A. Every test message is in B.** [build.py](build.py) draws the cases from a secret seed. The hashes of the requests and the key are in [MADE.sha256](MADE.sha256). The author's code follows when the test is over. We changed one line of the short version: rule 14 named only the manager, and now names the mechanic too.

## Step 1: does a prompt do it at once?

32 messages, no thought, [round 2's runner](../lora_function/quick.py) on Jupiter's processor. Four prompts: the whole rulebook, the short one, and each with 12 solved messages.

**A fifth way needs a program.** `facts`: Inkling only [writes down the nine facts](FACTS.md), also with 12 solved messages, and the judge's code applies the rules. Our reviewer named it as the strongest rival. It doesn't close the test, because it asks for something else: somebody has to write the rules as code first. But if it is as right as the LoRA, we say so first, and the LoRA may only claim that it needs no program and costs less for each message.

| The best prompt gets, of 32 | What follows |
| ---: | --- |
| 30 or more | Closed. A prompt does it |
| 29 or fewer | A LoRA is trained, and stock is asked with a thought |

The runner insists on a LoRA among its arms. It gets the unrelated one for SQL, without the rules. Nobody reads that arm.

## Step 2: the bar

Stock answers the same 32 with a thought and with the 12 solved messages: after the short rules at low effort, and after the whole rulebook at high effort. **The bar is the better of the two.** This doesn't decide whether the LoRA is trained. It says what the LoRA has to reach. The better of the two, the best prompt at once and `facts` are then also asked the other 96 messages. The choice falls after 32 and stays.

## Step 3: one LoRA

One ordinary LoRA with the settings of the [verse LoRA](../verse/lora/PLAN.md): rank 8 on every query, key and value matrix. It sees 1,200 messages in the A wordings with their right answers, each once, in 253 updates ([lessons.py](lessons.py), [train.py](train.py)). The checkpoint with the lowest loss on 32 further A messages wins. It never sees the rulebook's text, and no search is made. Then it answers the test messages at once, without the rules in the prompt.

| After | Closed if |
| ---: | --- |
| 32, 64 and 128 messages | it is more than 2 behind the bar |
| 128 | it isn't clearly ahead of the best prompt at once: at least 8 more right, where a coin toss does as well at most 1 time in 20 |

If it holds at 128, it is a LoRA worth replacing. That isn't a skill for G4 yet. A compact reversible file is then cut from it and has to match it on further messages, against an ordinary LoRA of the same size, with undo and nearby abilities checked.

## Limits

- **Code can decide these cases once the facts are known.** What a model adds is reading them from free text. A program with patterns finds the facts in both sets of wordings, because their author knew the patterns. Real customers write more freely.
- One invented rulebook, and messages from sentence patterns.
- With 128 messages, a LoRA that is truly 3 or 4 points worse than the bar can pass by luck, and an equal one can fail.
- If a rule changes, a prompt is edited in a minute, and a LoRA is trained again. That cost will be reported.
