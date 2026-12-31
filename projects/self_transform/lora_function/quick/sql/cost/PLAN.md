North-star link: [G4](../../../../README.md#g4-specialization) accepts "cost at equal quality", with everything charged. [Round 2](../RESULT2.md) of this skill counted only what is written.
Headroom check: in round 2 the LoRA got 109 of 128 right and looked-up examples 104, while the prompt with those examples read three times as much.

# Is the SQL LoRA worth it once reading is charged?

**Published before any of these answers exists.** Round 2 dropped the LoRA by its own rule, and that result stands. This is another question with another rule, on 128 new questions. We ask it because we saw in round 2 that the LoRA reads less, so round 2's own answers can't settle it.

**This corrects a decision of ours.** On the morning of 2026-12-26 we [ended this test on paper](../../../../NOT_RUN.md#g4-several-adapters-on-one-inkling-and-the-sql-lora-at-full-cost), because the LoRA saves less than 25% on a graphics chip. That cutoff was ours. The [method for G4](../../../../SPECIALIZATION.md#replace-one-specialist) says since 2026-12-20, by the owner's decision, that 25% is no requirement here. The same page put its hope in LoRAs that make a thought needless. [Two of those](../../../../verse/lora/RESULT.md#what-it-means) have missed since.

| Arm | Before the question | Thought |
| --- | --- | --- |
| `lora` | the tables | free to think. In round 2 it never did |
| `fast` | the tables, five sentences on the form of the result, three solved questions looked up for this one | none |
| `one` | the same, with only the closest solved question | none |
| `fixed` | three solved questions that never change, the tables, the five sentences | none |

`fast` was the best cheap prompt in round 2. `one` and `fixed` are new without a thought. All that `fixed` adds is read once, so it costs what the LoRA costs. `one` comes near that on a graphics chip. A thought isn't asked for: in round 2 it gained nothing over `fast` at 11 times the writing.

## The rule

The LoRA's saving against each prompt is counted in six ways: at the prices of this run, at those of a graphics chip (0.032 s for a token read, 0.25 s for one written), and there also with the 3.6 s that an answer needs to start; each with the tables read once for each database, or again for each question. Installing the LoRA once for each database is charged. The five sentences are charged to nobody, because a server could read them once.

**A prompt counts as the same price if the LoRA saves less than 10% against it in any of the six ways.** The prices themselves vary by more than that. `fixed` always counts so.

| After | Closed if |
| ---: | --- |
| 32, 64 and 128 questions | the LoRA is more than 2 behind any prompt |
| 64 | it is also fewer than 2 ahead of a prompt of the same price |
| 128 | it is also not clearly ahead of each prompt of the same price: at least 8 more right, where a coin toss does as well at most 1 time in 20 |

If it isn't closed at 128, one more prompt is asked on the same 128: **the five sentences alone**, without a solved question or a thought. It costs what the LoRA costs, and the LoRA needs the same clear lead over it. Only then is the LoRA a **teacher for cost**. That isn't a skill for G4 yet. Then a compact file is cut from it, which has to match it on further new questions, against an ordinary LoRA of the same size.

## The run

- **Questions:** the next 128 of round 1's draw from Spider's development part ([draw.py](draw.py)). No test of ours has asked them, and no two share a query on one database. The key stays on a third computer, and the hashes of the answers are published before they are marked.
- **Runner and grader:** [round 2's](../ROUND2.md), unchanged, on Jupiter's processor ([run.sh](run.sh)). The arms take turns in one process. 32 questions take about half an hour.
- [read.py](read.py) applies the rule and [count.py](count.py) counts what is read. [ASK.sha256](ASK.sha256) names the prompts. Spider's licence keeps them out of here.

## Limits

- **The rule was mended after the first run began, before any answer was marked or read.** An independent reviewer found that [read.py](read.py) could drop `fixed` from the same-price list, charged a database again in each step, and checked too little of each run. The five sentences alone were added then too.
- The prices on the graphics chip come from a Mac with 16 GB that reads the experts from its disk. A larger card reads much faster, and the saving shrinks. The processor's prices are for 12 questions at once.
- Asking again when SQLite reports an error isn't tested. It would help every arm.
- **One database was missing from the grader's list.** Round 1 never used `real_estate_properties`, so the grader refused step 2 before it made any mark. Its hash was added to [DATABASES.sha256](../DATABASES.sha256) from Spider's original download, whose copy equals the unpacked file. The grader's code is unchanged.
- About 20 databases are shared by the 128 questions, so they are not 128 independent draws.
- **We expect it to fail more often than not.** If the LoRA's true lead over a prompt of the same price is 8 of 128, the last rule passes about half the time, and there may be two such prompts.
- The LoRA's author trained it on Spider's training part, and these questions come from the same collection. Spider has been public since 2018, so every arm may have seen them.
- Without looked-up examples nobody needs the 6,929 solved questions at hand. We don't charge for keeping them.
