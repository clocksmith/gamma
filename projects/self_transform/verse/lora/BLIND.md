North-star link: a skill that passes here is the first that may start fitting for [G4](../../README.md#g4-specialization).
Headroom check: [measured](../RESULT.md) on 12 requests. A thought gets 8 right for 946 tokens each, the best cheap prompt 1.

# Blind test: can the LoRA replace the thought on new orders?

**It runs only if the LoRA gets 14 of the 24 in [the first test](PLAN.md#the-rule).** This page and [the hashes of the orders](BLIND.sha256) were published before the LoRA was asked anything.

- **New orders from another model family.** Ten Codex (GPT) sessions wrote 312 orders by [one contract](BLIND-WRITE.md): 48, eight times 32, and 8 more for a scheme that was one short. Claude had written the training poems and the first requests. All but the first had a list of words already used, and eight had a field to keep to. [blind.py](blind.py) dropped 91 that come near a training poem, a tested request or one of the two examples, and 68 that come near each other. A hash picked 128 of the rest, 16 for each rhyme scheme. Nobody here has read them.
- **Four ways, all on Jupiter's processor.** The LoRA at once. Stock with up to three `retry` rounds after the marker's message. The better of stock and stock with two examples, going by the first test; if they tie, with examples. And stock with a thought at effort 0.2, as before. It has 2,400 tokens for thought and poem together, twice the earlier limit, in a window of 3,072. The cheap ways keep the first test's settings: effort 0.2, the answer opened, 400 tokens, a window of 2,048.

## Steps and rule

The orders come in steps of 32, 64 and 128, counted together. In each step the three cheap ways go first. The hashes of a step's answers are published before they are marked.

| When | It stops as failed if |
| --- | --- |
| After the cheap ways of each step | the LoRA isn't ahead of `retry` and of the other cheap way, or writes more than 150 tokens for each poem on average |
| After the thought of each step | the LoRA is more than 2 right answers behind the thought |

It passes if it reaches 128 without stopping and three things hold:

1. **Against the thought:** at most 2 fewer right.
2. **Against each cheap way:** the lead is clear, by a one-sided sign test on the orders where only one of the two is right, at 0.05.
3. **The poems are worth reading.** Gemini (`gemini-4-neon-xhigh`), which wrote none of them, sees the first 32 orders, by the hash of their text, where the LoRA and the thought are both right in form. For each it gets the order and the two poems as A and B, once each way round, every time in a new session. It isn't told where they come from. The question is always: "Two poems were written for this order. Which one would you rather send to the person who ordered it? Judge sense, fit to the order and language, not rhyme or syllables. Reply with A or B only." A choice counts only if both rounds name the same poem. The LoRA needs at least 40% of the choices that count. If fewer than 10 count, it doesn't pass.

Passing means that the LoRA may be the source for a weight change. It doesn't qualify a skill, and G4 stays open.

## Limits

- **The stop at 2 behind is strict.** It comes from [the goals](../../README.md#what-done-means), and we keep it. A LoRA exactly as good as the thought can fail it by luck, perhaps about as often as not. So a pass means much, and a stop here doesn't show that the LoRA is worse.
- The marks cover form. One judge model stands in for readers, and its replies can vary from run to run.
- One LoRA from one training run, one kind of order, English only.
- A thought that is cut at 2,400 tokens counts as wrong. We report how many were.
- The script that applies these rules isn't written yet. It is published before the first order is asked.
