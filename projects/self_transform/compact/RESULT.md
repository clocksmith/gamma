North-star link: engineering beside the [goals](../README.md#project-goals), not one of them. A smaller Inkling 2 Mini would make every goal's runs cheaper.
Headroom check: four changes would take [18.88 GB to 14.75 GB](PLAN.md#what-could-be-saved) and nearly halve the bytes read for each token.

# Result: all four sets of 4-bit weights pass the check on the processor

**With everything at 4 bits, Inkling gets 106 of 128 database questions right, without a thought. The original gets 107.** [The rule](PLAN.md#the-trial), fixed beforehand, lets a version be at most 2 behind after 32, 64 and 128 questions. All four versions pass at each point.

**No gain in speed, memory or time was measured.** The trial used no converted model. It unpacked the 4-bit weights and ran them in the processor's 32-bit arithmetic.

| Version | Saves | Right of 128 | Lead after 32, 64, 128 | Won, lost | Same query as the original | Tokens written |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| original | | 107 | | | | 4,557 |
| `experts`: layers 20 to 23 | 1.91 GB | 107 | 0, 0, 0 | 0, 0 | 124 | 4,577 |
| `head` | 0.66 GB | 107 | 0, 0, 0 | 0, 0 | 119 | 4,560 |
| `attention` | 0.90 GB | 107 | 0, +1, 0 | 1, 1 | 75 | 4,921 |
| **`all`**, with the embedding | **4.13 GB** | **106** | 0, +1, −1 | 1, 2 | 74 | 4,930 |

"Same query" ignores spaces and line breaks. The savings are worked out from the file's manifest, not measured.

**The same text.** Each version also read 24 chats that the original wrote, thoughts included. At 4,707 places we compared its first choice for the next token with the original's. A version stops above 10%.

| Version | Another first choice | In its worst chat |
| --- | ---: | ---: |
| `experts` | 0.6% | 1.9% |
| `head` | 0.5% | 1.2% |
| `attention` | 3.5% | 6.3% |
| `all` | 3.9% | 7.0% |
| the planted fault | 19.9% | 26.4% |

The planted fault read 12 of the chats and crossed the line, as it had to.

## What it means

**The experts and the head, each on its own, left nearly every query as it was:** 124 and 119 of 128. Together they would save 2.57 GB, 13.6% of the model. The two were not run as a pair, only within `all`.

**4-bit attention kept the score on these questions and rewrote 41% of the queries.** It also wrote 8% more tokens, which would eat part of any gain in speed. And it is where a gain could come from, because it reads 32.3% fewer bytes for each token. A change this visible needs a wider test before anyone relies on it.

**How large a loss could hide.** `all` lost 2 questions of 128. A version that truly spoils 5 in 100 would lose so few about 1 time in 20, so anything up to that isn't ruled out. For `attention`, which lost 1, the limit is about 4 in 100, and for `experts` and `head`, which lost none, a little over 2. These limits leave out what was won and treat the questions as independent. They share 32 databases, so the true limits are wider.

## Checks

- [The answers](made/ANSWERS.sha256) were hashed and pushed before any was marked, in commit 62b595c96. The code, texts, questions and weights are [the ones locked beforehand](made/PINS.sha256), and the trial checked them before it started.
- They were marked by running each query, with [the grader of goal 4's SQL rounds](../lora_function/quick/sql/GRADER.sha256). Its second count, which forgives extra columns and order, gives 112 for all five.
- [read_smaller.py](read_smaller.py) is unchanged since before the first answer.

## Limits

- One kind of question, answered without a thought in short queries. The 24 chats are the only look at long thoughts, and there each version read the original's thought and never wrote its own.
- Spider's databases have been public since 2018, so the model may have seen the questions.
- Doppler's own 4-bit code for the GPU can round differently. It has answered only 13 of these questions so far (see below), so right answers there have to be counted again.

## Next

The converted copy now exists, with its own name and hashes. Triangle 2 made it on 2026-12-25: 14.75 GB, with the original untouched. It opens and answers in Chrome on a Mac's graphics card, with Doppler unchanged.

**A first look, not a score.** Triangle 2 asked it 13 of the 128 questions. All 13 are ones where the 4-bit answer had differed from the original's here. On 11 the copy wrote the same text as the 4-bit weights had on the processor. Nine answers were saved, and each got the same mark as on the processor.

A [first timing against the original](TAB.md#what-happened) broke off. In [the second](FAIR.md#what-happened), with the same graphics memory for both, the copy needed 25% less time on eight questions that both answer at the same length. Whether it answers as well is [still open](quality/RESULT.md): on 128 new questions of four kinds the copy got 99 right and the original 106. Nothing runs on Jupiter's graphics card until it is cleared for Inkling.
