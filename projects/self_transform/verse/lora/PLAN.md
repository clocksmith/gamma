North-star link: [G4, replace one specialist](../../README.md#replace-one-specialist) starts from a LoRA that does what cheaper help can't. Verse would be the second skill.
Headroom check: [measured](../RESULT.md) on 12 requests. A thought gets 8 right for 946 tokens each, and the best of three cheap ways gets 1.

# Can a LoRA write rhyming verse without the thought?

**Published before the training starts.** One ordinary LoRA learns to write the poem at once. It is one run, with no search.

- **Poems.** Four new sessions [wrote](WRITE.md) 72 orders each, with a poem for each order. They knew neither the study nor the tested requests. The [marker](../verse.mjs) checked every poem. 229 of the 288 are used. [build.py](build.py) leaves out orders that come near a tested one: the same word that must appear, or two words of the subject in common. A hash holds 32 back to choose the checkpoint, and 197 are learned from.
- **Training.** [train.py](train.py) is the [odd-one-out trainer](../../odd_one_out/lora/train.py) with longer rows: rank 8 on every query, key and value matrix, Adam at 0.001, two rounds over the poems. If the loss on the 32 hasn't fallen by a tenth after the first round, it stops there. The checkpoint with the lowest loss wins.
- **Test.** Round 2's unchanged [runner](../../lora_function/quick.py) asks all 24 requests at once on Jupiter's processor, in three ways: stock, with the two examples, and with the LoRA. A reply has 400 tokens, and the longest poem needs about 100.
- **A stronger cheap rival,** which our reviewer asked for: `retry`. Stock writes at once, the marker says what is wrong, and stock tries again, up to three more times. The marker is a small program, so whoever has it can do this without a LoRA.

## The rule

With a thought, stock Inkling got 14 of the 23 it was asked.

| The LoRA gets, of 24 | What follows |
| ---: | --- |
| 14 or more | A **blind test on new requests**, against the thought with twice the limit, `retry`, and the best other cheap way |
| 8 to 13 | One second LoRA with about twice the poems. After that only 14 counts |
| 7 or fewer | Closed |

It is also closed if `retry` gets as many right as the LoRA, or if the LoRA writes more than 150 tokens for each poem on average, because a thought could hide there. The reader that applies this is published before the 24 are asked.

## Limits

- We have seen the marks on these 24, so this is a screen. Only the blind test can support a claim.
- The thought was measured in a browser on another machine. The blind test asks every way on one machine.
- The marks cover form. If the LoRA passes, the blind test also lets a judge compare its poems with the thought's, without knowing which is which. A LoRA that rhymes and says nothing is no use, so we read its 24 poems before going on.
- An independent reviewer read this plan before the training.
- One model family wrote the training poems and the tested requests.
