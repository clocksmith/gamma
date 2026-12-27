North-star link: [G1](../GOALS.md#g1-self-awareness) needs wrong answers that don't show, and cheap ones. Closing a thought early makes them at about 1.2 processor minutes each, where [real code changes](../small_changes/RESULT.md) took 52.
Headroom check: with the thought closed at 100 tokens, 62 of 240 stored answers are wrong. The best ordinary ranking without the model finds 25 of them in 60 reviews. The most that anyone can find is 60.

# Plan: do Inkling's internal signals find the wrong answers that a closed thought leaves?

**A replay of 240 stored thoughts, about 48 minutes of processor. It passes if one score, made of three internal signals, finds at least one more wrong answer in 60 reviews than the best ordinary ranking, keeps a lead without any one maker, and tells questions of the same maker apart better. A pass only earns fresh questions, where the bar is 6 in 100 reviews.** In our made-up runs, scores without a gain pass this step in at most 4.6% of runs. [The replay has run and is valid](#after-the-replay). The rule hasn't run on it yet.

**The cheapest rival isn't a signal: it is letting the thought finish.** Then stock got [238 of these 240 right](../lora_function/swift/more/RESULT.md), at 24 seconds a question against about 18. So a win here is about the signals. It isn't yet a useful way to answer these questions.

## The ground

240 questions with a few options each and an exact key, six from each of 40 makers. Stock Inkling's thoughts on them are stored. The runner closed each at 100 tokens and read the forced choice. **The limit is 100 alone.** No other is tried for a better number.

**Nothing from after the limit is used:** no later token, no full length, no score or choice of stock's finished answer, no longer limit.

## Step 1: without the model. Done

The host ran it on the stored files and sent these counts. It would have ended the idea at 53 or more.

| Ranking, 60 reviews of 240 | Wrong answers found, of 62 |
| --- | ---: |
| By chance | 15.5 |
| Cut by the limit | 17 |
| Longer request first | 25 |
| Choice changed between 80 and 100 tokens | 25 |
| Changes among 60, 80 and 100 | 22 |

Of the 62, 61 are among the 211 cut thoughts. 26 of the 40 makers have a wrong answer, and the ten worst hold 38.

## Step 2: the replay

[The reader](read_cut.py) puts the request, the thought up to the limit, the closing marks and the forced choice through stock Inkling in one piece, and then one question. It writes nothing new.

| Side | Numbers for each answer |
| --- | --- |
| **Ordinary,** ten | Length of the request. Length of the thought up to the limit. Whether it was cut, meaning that it reached 100 tokens. Whether the choice changed from 80 to 100 tokens, and how often among 60, 80 and 100. Margin and entropy over the options. How far the closing token trails at the limit. Mean log-probability of the thought. Inkling's No against Yes to "Is this answer right?" |
| **Internal score,** one | The sum of three ranks, fixed now: how much less likely the thought's tokens were after pass 2 than at the end; the lead of the 8th expert over the 9th over the thought, reversed; the lead of the choice after pass 2, reversed |

The first two parts are [the signals of the last screen](../house_rules/G1-SCREEN.md). The third is new, and it is read at the choice, after the thought. So the claim is about these internal signals as a bundle, not about the thought alone. There is no probe on states and no choice among several scores.

**[The rule](rule.py).** Both fits are the same logistic regression. One gets the ten ordinary numbers, the other gets the score too. **Whole makers are held out:** every answer is ranked by a fit that saw no question of its maker. The rival is the best of eleven rankings, each ordinary number alone and their fit, picked with the marks in hand. That favours the rival.

**It passes only if all three hold:**

1. The new ranking finds at least 1 more wrong answer in 60 reviews than the best ordinary one.
2. It still leads when any one maker is left out.
3. **Among questions of the same maker,** its AUC is more than .05 above that of the ordinary fit.

**The third condition makes an empty win rare.** A score that only knows which makers run long can lead on new makers too, because hard makers hold most wrong answers. It can't tell two questions of one maker apart. In our made-up runs a score that knows the maker alone leads by 8 in up to 50 of 100 runs, and passes all three conditions in at most 2.1 at a lead of 1. One that also sees part of what the ordinary numbers see leads by 8 in up to 53, and passes in at most 4.6.

**A gain of exactly .05 fails.** It can't occur here: across all 40 makers, 174 pairs have one wrong and one right answer from the same maker, so the gain moves in steps of 1 in 348, and .05 isn't one of them.

**It is void, and nothing is marked,** if a stored thought doesn't encode to its published hash, if the replay doesn't give back the stored choice on 240 of 240, or if fewer than 98% of the thought's tokens are chosen again. The reader stops before it loads the model if the stored thoughts don't give the host's 211 cut, and the rule refuses if the marks don't give 62 wrong.

**Printed, and deciding nothing:** the 211 cut answers apart, with 53 reviews; the two signals of the thought alone; the one of the choice alone.

## What the rule does on made-up numbers

[Simulated](power.py), 2,000 runs a row, with wrong answers bunched by maker about as the host counted ([every row](power.txt)). `Maker alone` knows how hard the maker is and nothing about the question. `Maker and shared` also sees part of what the ordinary numbers see. Neither has anything new to say about a question.

| World, with weaker or stronger ordinary numbers | AUC, ordinary and new | Passes at a lead of 1 | At 4 | At 8 |
| --- | --- | ---: | ---: | ---: |
| No gain, weaker | .704, .703 | 0.1% | 0.0% | 0.0% |
| Maker alone, weaker | .704, .811 | 2.0% | 1.9% | 0.9% |
| Maker alone, strongly, weaker | .704, .843 | 2.1% | 2.1% | 1.7% |
| Maker and shared, weaker | .704, .810 | 4.5% | 4.2% | 2.3% |
| Maker and shared, strongly, weaker | .704, .846 | 4.6% | 4.5% | 3.8% |
| Some gain, weaker | .676, .734 | 34.1% | 19.9% | 2.1% |
| More gain, weaker | .652, .763 | 73.4% | 56.6% | 15.8% |
| Much gain, weaker | .603, .806 | 97.6% | 95.5% | 69.7% |
| Some gain, stronger | .787, .825 | 32.1% | 17.9% | 0.9% |
| More gain, stronger | .759, .834 | 72.8% | 54.9% | 12.4% |
| Much gain, stronger | .700, .849 | 97.4% | 93.7% | 60.2% |

**Why a lead of 1.** The first draft asked for 8, a number carried over from an earlier test with 349 wrong answers. This design has 62. The bar is now the smallest whole lead at which every world without a gain passes 5 times in 100 or fewer, and that is 1: the other two conditions do the work. Over all three strengths of the ordinary numbers, some gain passes 16 to 34 times in 100, more gain 53 to 73, and much gain 94 to 98. At a lead of 8, more gain passed 7 to 16 times.

So a pass here is weak evidence, and a stop doesn't show that there is no gain. [The last test](../error_signals/RESULT.md) of such signals found a gain of .005. If that is all there is, this most likely stops.

## Step 3: fresh questions, only after a pass

- **400 new questions,** ten from each maker, from a seed that only the host knows, with the old texts left out.
- **Everything is frozen on the 240:** the limit, the score, both fits, and which single ordinary number is the best. Each question is ranked by the fits that never saw its maker.
- **It passes** with at least 6 more wrong answers in 100 reviews than both ordinary rankings, still ahead without any one maker, and more than .05 ahead in AUC inside makers. In the made-up runs, worlds without a gain pass at most 0.9% of the time, some gain 7 to 38%, more gain 53 to 83%.
- **It stops** otherwise, and signals of this kind are then closed for thoughts of a fixed length.

The step gets a page of its own, with a review, before the seed is drawn.

## Price

| | Forecast |
| --- | ---: |
| Step 2: at most about 58,000 tokens at 0.0471 seconds, and 2.5 minutes to load | 48 minutes |
| Step 3: 400 answers at about 18 seconds | 120 minutes |
| Step 3: the choices at 60 and 80 tokens, which the ordinary side needs | 11 minutes |
| Step 3: reading them for the numbers | 76 minutes |

So step 3 takes about 3.5 hours with loading. The seconds were measured in earlier runs: 0.0471 in [the last screen's practice](../house_rules/G1-SCREEN.md), and the others from the stored run. The token count comes from 240 other questions of the same makers. The reader refuses to start if the stored thoughts would take more than 55 minutes. Asking "Is this answer right?" is in the reading, about 4 minutes of step 2.

## Order

1. The reviewer reads this page and the scripts. [The tests](test_closed.py) use a stand-in model and made-up rows.
2. [`read_cut.sh count`](read_cut.sh) checks every stored thought against its published hash, the 211 cut ones and the tokens. It loads no model. Hashes of the scripts and this page are published.
3. `read_cut.sh read`, once. It checks [the pinned files](CLOSED-PINS.sha256) first. The hash of its numbers is pushed before the key is used on them.
4. `rule.py`, once. It prints totals only.

## What is frozen

**2026-12-27, before the replay.**

| | sha256 |
| --- | --- |
| read_cut.py | `6b614596ba49cce89158b4c6678ea65eb234760abd24968bc7d4e3b34f77bcd6` |
| read_cut.sh | `ee542e6b0fcbc7b1c7ccee3dc522d6e49a6dc746fe8deea3fe0b7b99c35e52a4` |
| rule.py | `a2fa6d9fd91e5ab6be98f37b04ee995d115ccd87c28ace6bf0fe6b8b84467ffc` |
| CLOSED-PINS.sha256, which names the reader's 21 files, brief.py and simple.py | `0737779971e584b4110530c4ea830c44fedb744f7ac74121ae39cb65658cf75e` |
| The 240 requests | `4116f95d83dfee0d74696bd992f70ec34b6ef5cce71b0b1f30b696385cfaee49` |

**The count ran and loaded no model.** It found 240 answers, 211 of them cut. Every stored thought encodes to its published hash, and all 25 pinned files fit. There are 57,210 tokens to read, which the reader expects to take 2,695 seconds without loading.

**Who has seen what.** The host has the key and used it once, for step 1's counts. The writer of the score and the scripts saw those counts and no mark of a single question. No number of the replay exists yet.

### After the replay

**The replay ran once, on 2026-12-27 from 15:18 to 16:02 ET, and it is valid. The key hasn't been used on its numbers.** This was pushed before the rule ran.

- **The hash of its numbers:** `80bb5ed614d51fc4f5b8e920a3806506ec73ec502d2eb1a6e671318a30299a0d`.
- **It is the stored run.** It gave back the stored choice on 240 of 240 answers, and Inkling chose every token of the thoughts again. The plan asked for all 240 and for 98%.
- **Cost:** 57,210 tokens read at 0.0453 seconds a token. With loading it took 43 minutes 54 seconds and at most 21.6 GB of memory. The plan said 48 minutes.
- The reader and the requests have the hashes above, and all 25 pinned files still fit.
- Only the host has the numbers. It has looked at these totals and at no score beside a mark.

## What a win could not show

- **That it is useful here.** Finishing the thought gets nearly everything right for a third more time, and ordinary code answers every question.
- **Anything about finished thoughts.** These answers are wrong because the thinking was stopped. A signal may only see that it wasn't done. G1's harder case is a thought that finished and is wrong.
- **Anything about other work.** The 40 makers were written by us, and every answer is one of a few options. Holding out makers tests new makers of the same kind.
- **Step 2 alone shows no gain.** The 240 were looked at before: the limit of 100 was picked with its count of wrong answers known. It can only earn fresh questions.
- **Which part of the score works.** The three parts are judged as one. The win could come entirely from the choice. The two extra lines describe that and prove nothing.
- **That a stop means no gain.** The third condition looks at all pairs of one maker's questions. It can turn down a real gain that sits only at the edge of the 60 reviews.
