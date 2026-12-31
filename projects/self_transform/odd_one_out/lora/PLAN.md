North-star link: [G4, replace one specialist](../../README.md#replace-one-specialist) starts from a LoRA that does what cheaper help can't. If this one works, a compact file cut from it has something to match.
Headroom check: [measured](../CHEAP-RESULT.md). A thought gets 219 of 236 puzzles right for 106 tokens each. The best prompt without a thought gets 199.

# Can a LoRA find the odd word without the thought?

**Published before the training starts.** One ordinary LoRA learns to answer at once. It is one run, with no search. An independent reviewer read this plan first. The looked-up puzzles, the limit on tokens and stricter checks in the reader are the reviewer's.

- **Puzzles.** Four new sessions [wrote](WRITE.md) 504 puzzles without knowing the study. [build.py](build.py) dropped 136 that come near a tested puzzle (three words in common) and 59 that come near each other. Of the remaining 309, one of two further sessions judged each without its answer, and named the author's word for 302. A hash holds 48 back to choose the checkpoint. The other 254 are used twice, the second time with their words in another order.
- **No spelling puzzles.** The thought gains nothing there, so there is nothing to replace.
- **Training.** [train.py](train.py): rank 8 on every query, key and value matrix, Adam at 0.001, eight puzzles for each of 64 updates. These are the settings of [the shader LoRA](../../wgsl/lora/PLAN.md), but for the batch. The round with the lowest loss on the 48 wins.
- **Test.** Round 2's unchanged [runner](../../lora_function/quick.py) asks the same 236 puzzles at once in four ways: stock Inkling, with eight fixed solved puzzles, with eight looked up from the 302 (`near`), and with the LoRA. They are marked as before.

## The rule

| The LoRA gets, of 236 | What follows |
| ---: | --- |
| 215 or more | It is at most 4 behind the thought. A **blind test on new puzzles** follows, against the thought, `named` and `near` |
| 205 to 214 | One second LoRA with about twice the puzzles. After that only 215 counts |
| 204 or fewer | Closed. A prompt gets nearly as much |

It is also closed if `near` gets 215 or more, because then the solved puzzles do it without a LoRA. And it is closed if the LoRA writes more than 4 tokens for each puzzle on average, because a short thought could hide there.

## Limits

- The 236 puzzles were asked before, and we have seen their results by kind and level. This is a screen. Only the blind test can support a claim.
- One model family wrote the training and the tested puzzles. Of the 254, 52 name a category in the same words as a tested puzzle, such as a season or a tense. A gain may partly be shared categories, and the blind test has to report that apart.
- Inkling must also keep its facts if the LoRA stays installed. The run counts them on 15 known questions. It is reported and doesn't decide here.
