North-star link: engineering beside the [goals](../../GOALS.md), not one of them. It decides whether the [faster 4-bit Inkling](../FAIR.md) can stand in for the original in a browser tab.
Headroom check: in practice the original got 13 of 16 other questions right, so there is plenty for the copy to lose.

# Does the 4-bit Inkling answer as well as the original?

The [4-bit copy](../RESULT.md) is 4.13 GB smaller, and on a Mac mini it needed [25% less time](../FAIR.md#what-happened). On the processor it got 106 of 128 database questions right, the original 107. But it rewrote 41% of the queries. That is one kind of question, on one kind of hardware. This test asks other kinds, on a graphics card, as a person would in the tab.

**What is asked.** 128 new questions, 32 of each kind. Every kind has a program that marks the answer. No other model judges.

| Kind | What Inkling has to do | Right means |
| --- | --- | --- |
| Sums | everyday calculations in several steps | the last line holds the right result |
| Programs | a small JavaScript function | it gives the right result for every one of 4 to 7 inputs |
| Facts | pull facts out of notes that are corrected further down, as JSON | nothing but the JSON, equal in every value |
| Rules | a short text that keeps three to five strict rules | it keeps all of them |

The [programs](programs.mjs) are written by hand. The others are [drawn by a seed](questions.mjs), so nobody picked them for one version. The same file holds the right answers and the checks. [A test](test_ask.mjs) confirms that each check accepts right answers and refuses wrong ones.

**How.** [ask.mjs](ask.mjs) asks in Chrome on Mercury, a Mac mini with an M6 chip and 16 GB of memory. The settings are those of [the speed test](../FAIR.md): the tab's own, the same limit for graphics memory, and a larger expert store for the copy. Each question goes through the model's chat template without a thought, which is how the tab chats unless told otherwise. An answer may have 800 tokens. Both versions always take the likeliest token.

**The order.** Eight groups of 16 questions, four of each kind. Both versions answer a group before the next one starts, and they take turns in going first. Each group opens a fresh browser and model.

## The rule

After 32, 64 and 128 questions the program counts how many each version got right.

| After | The copy is behind by | Verdict |
| ---: | ---: | --- |
| 32 | 6 or more | **Worse.** The test stops |
| 64 | 8 or more | **Worse.** The test stops |
| 128 | 3 or fewer, or it is ahead | **As good, as far as this test can see** |
| 128 | 4 to 9 | **Open.** 128 more questions follow, under a plan of their own |
| 128 | 10 or more | **Worse** |

How often each verdict comes up, by a simulation. The first column says how many more in 100 questions the copy truly spoils. Besides, each version alone gets 6 in 100 right by chance.

| True loss | As good | Open | Worse |
| ---: | ---: | ---: | ---: |
| 0 | 81% | 18% | 1% |
| 3 | 47% | 42% | 11% |
| 5 | 26% | 46% | 28% |
| 8 | 8% | 33% | 59% |
| 12 | 1% | 11% | 87% |

So "as good" makes a loss of 8 in 100 unlikely. It doesn't rule out one of 3 to 5.

**Also reported, without a verdict:** the marks for each kind, the tokens written, the total time, and how many answers were cut at 800 tokens. In the speed test both versions wrote equally long answers. Here they write what they want, so this shows the time that a person would notice.

**If a group fails,** the whole run starts again once. If more than 0.01 GB of weights comes from the test server instead of the browser's storage, for an answer or an opening, the marks still count but the times don't.

## Practice before the plan was fixed

Only the original practised, and none of its practice questions is among the 128.

1. **The first 16 questions were too hard.** The original got 5 right. It skipped the calculation in half of the sums and guessed. Now a sum asks for the calculation first, two kinds of facts need less mental arithmetic, and the rules are a little looser.
2. **The second 16, newly drawn, went as hoped:** 13 right, with 4 of 4 sums, 4 programs, 3 facts and 2 rules. Every wrong answer was read, and the checks had judged them correctly. The four practice programs are easier than most of the 32 real ones.

An answer took the original about 26 seconds, and each of the 16 openings takes about 40. So the whole test should take up to two hours.

## Limits

- One computer, one browser, English only, one message at a time, no thought.
- The questions are short and made by a program or by one author. They stand for clear tasks with one right result, not for conversation or taste.
- Whoever wrote the questions knew that the copy is smaller. No question was tried on the copy beforehand.
- The verdict counts all four kinds together, so a loss in one kind can hide behind the others. That is why the marks for each kind are shown.
- The marks are strict. A right fact with a word of comment around it counts as wrong, for both versions alike.
