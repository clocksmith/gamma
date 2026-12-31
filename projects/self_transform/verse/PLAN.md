North-star link: rhyming poetry is on the owner's shortlist for [G4](../README.md#g4-specialization), and no test has covered it. G4 also needs a second skill.
Headroom check: this is the headroom check, and it is small on purpose. It stops after at most 60 minutes for each stage.

# Does Inkling write rhyming verse to order?

**Published before any answer exists.** Stock Inkling writes short poems for cards, shop doors and children, with a rhyme scheme, a length for each line and one word that must appear. [verse.mjs](verse.mjs) holds the 24 requests, asks them and marks them with a pronouncing dictionary.

| Way | What it gets |
| --- | --- |
| `once` | the request, and it answers at once |
| `shown` | two finished requests before it, and it answers at once |
| `thought` | the request, and it may think first at effort 0.2 |

## The rule

**Stage 1: the first 12 requests.** `once` and `shown` go first.

1. If either gets **10 or more** right, the skill is **closed**: Inkling has it already. The thought isn't asked.
2. Otherwise the same 12 are asked with a thought. It goes on only if one of these holds:
   - the thought is at least 3 ahead of both others, or
   - no way gets more than 6 right.
3. Anything else is **closed: no clear room**.

**Stage 2: the other 12.** Counted over all 24: 20 or more at once closes it. A thought at least 6 ahead means **room in cost**, and no way above 12 means **room in quality**. Then a LoRA may be planned, with new requests. Anything else is closed.

A poem is right if it has the lines, the word, line ends that differ, the syllables and the rhymes. The marking is generous: "cot" rhymes with "caught", and "tree" with "memory". An end word that the dictionary lacks counts as wrong, and we list these. A reply has 1,200 tokens, thought included. One that is cut counts as wrong, and the result says how many were. If the 60 minutes end before a stage is whole, the rule isn't applied and the stage counts as undecided.

## Where it runs

On Mercury's graphics chip, in Chrome, with the original weights. So it runs beside the tests on Jupiter's processor and takes nothing from them. This path isn't checked against the processor's answers, so the result only picks the next step. One request from outside the 24, with a thought, was asked first to see that asking works. It took 673 tokens and 163 seconds. The limit was 700 tokens then, so it was raised.

**Added while stage 1 ran, before anyone looked at a mark:** the reader was repaired. As first published it would have called a run without answers "closed", and it ignored the time limit. Now only whole stages get a verdict, with each request once for each way, and everything else is undecided. A stage that ran out of time is reported apart from replies that were cut. The requests, the marking and the rule are the same. [MADE.sha256](MADE.sha256) names the version that asks.

## Limits

- Twelve requests are few. If Inkling's true share is 80%, one way alone reaches 10 of 12 a little more than half the time.
- It marks form. Whether a poem is good is for a person to say.
- The dictionary is the CMU Pronouncing Dictionary, named by its hash and not kept here.
