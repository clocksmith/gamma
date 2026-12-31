North-star link: rhyming poetry is on the owner's shortlist for [G4](../README.md#g4-specialization), which needs a second skill.
Headroom check: the first 12 poems ran out of time and stay undecided. They hint at room: 1 of 12 right at once, 1 of 12 with two examples, 6 of 11 with a thought.

# Rhyming verse: the first stage, and a second one on new requests

## The first stage is undecided

[The plan](PLAN.md) gave it 60 minutes, and one poem with a thought was still to come. By its rule the stage has no verdict.

| Way | Right | Tokens written for each poem | What went wrong |
| --- | ---: | ---: | --- |
| `once` | 1 of 12 | 53 | rhymes 5, the word 2, syllables 2, one end word used twice 2 |
| `shown` | 1 of 12 | 230 | rhymes 7, syllables 2, two replies that didn't stop |
| `thought` | 6 of 11 | 955 | rhymes 2, cut at 1,200 tokens 3 |

**A mistake of ours:** the answers were marked before their hash was published. The rule in this repository is the other way round. The file on the Mac that asked and our copy have the same hash, [now published](ANSWERS.sha256). The marking is a program, unchanged since before the run. The request that is missing won't be asked afterwards.

## The second stage

**Published before any of these 12 is asked.** It asks the other 12 requests of the plan in the same three ways, with the same limit of 1,200 tokens. Our reviewer proposed a fourth, which costs little: `ends` also gets the two examples, and lists the last word of each line before the poem. That is a very short thought. They count alone, because we have seen the first 12. The stage gets 90 minutes and not 60, since the first showed that a poem with a thought takes 2 to 5 minutes.

| Of the 12 | What follows |
| --- | --- |
| `once`, `shown` or `ends` gets 10 or more | Closed. Cheap help is enough |
| `thought` is 3 or more ahead of all three | Room. A LoRA may be planned, with new requests |
| No way gets more than 6 | Room, in quality. The same |
| Anything else | Closed: no clear room |

If the time ends first, verse is dropped for now. It isn't tried a third time in this form. This time the hash is published before the marking.

[verse.mjs](verse.mjs) asks, marks and applies the rule with `--read-second`. The 12 requests and the marking haven't changed. In `ends` the first line isn't part of the poem. [MADE-2.sha256](MADE-2.sha256) names the version that asks.
