North-star link: rhyming poetry is on the owner's shortlist for [G4](../README.md#g4-specialization), which needs a second skill.
Headroom check: this was the headroom check, on 12 requests that count and 12 that ran out of time.

# Result: on 12 orders for rhyming verse, only a long thought helped

**With a thought it got 8 of 12 poems right. The best of three cheap ways got 1.** By [the rule](SECOND.md), fixed before these 12 were asked, that is room for a LoRA.

| Way | Right, of 12 | Tokens written for each poem | What went wrong |
| --- | ---: | ---: | --- |
| `once`: at once | 0 | 52 | syllables 6, rhymes 3, one end word used twice 3 |
| `shown`: with two examples | 1 | 193 | rhymes 5, syllables 3, a reply that ran on 2, an end word that the dictionary lacks 1 |
| `ends`: the end words listed first, with two examples | 0 | 439 | replies that ran on 4, syllables 2, the word 2, rhymes 3, one end word used twice 1 |
| `thought` | **8** | 946 | all four were cut at 1,200 tokens |

- **Every poem that it finished after a thought was right.** Its four misses were cut by our limit. So its true share may be higher, at more cost.
- **It is slow.** On a Mac's graphics chip a poem with a thought takes almost four minutes, and at once about 19 seconds.
- **Two end words that the marker counts as faults** may pass for a reader, such as "hands" and "grand". One poem failed only because the dictionary lacks "unscarred". Even with both counted as right, `shown` would have at most 3.

The first 12 requests, which don't count, agree: 1, 1 and, with a thought, 6 of 11.

## Checks and limits

- [The hash of the answers](ANSWERS.sha256) was pushed before any mark was read, in commit 8130455a2. For the first 12 it was [the other way round](SECOND.md).
- The marks cover form only: lines, one word, syllables, rhymes. Whether a poem is good is for a person to say.
- This path, a browser on the graphics chip, isn't checked against the processor's answers.
- Twelve requests are few, and one kind of order. We tried three cheap prompts and no second try after a fault. They only choose the next step.

## Next

[A LoRA that writes them at once](lora/PLAN.md) got [2 of 24](lora/RESULT.md). Verse is closed.
