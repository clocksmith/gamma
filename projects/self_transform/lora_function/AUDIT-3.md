# Third regime audit for G4: knowledge that can be written down

**Stop testing knowledge that can be written as rules or a table. The next candidate is knowledge that only decided cases hold, and it starts with [a free count](../intents/COUNT.md).** No model runs for that.

| Target | What stock lacked | What supplied it | Best rival | The LoRA |
| --- | --- | --- | ---: | ---: |
| [A shop's rulebook](../house_rules/RESULT.md) | invented rules | the rules in the prompt, and a thought. A program got 29 | 31 of 32 | 9 |
| [Repair kits](../kits/ARMS.md) | about 3,000 kit numbers | a table behind a program, with Inkling as reader | 29 of 32 | not trained |

**Both split in two: reading a message, and applying something that can be written down.** Stock reads well enough, and a thought, a table or a program does the rest. Only the rulebook tested a LoRA. So neither shows a limit on what an adapter can hold.

## What is left

**Cases without a written rule.** Thousands of messages were decided by people, and the decisions are all there is. The candidate is a public set of bank customers' messages in 77 intents. In [its paper](https://arxiv.org/abs/2003.04807), table 3, training helps there: a BERT trained on all examples gets 93.66% right, and the same BERT kept fixed gets 87.19%. But a fixed pair of sentence encoders gets 93.36% there, so training isn't the only way to that score.

## What our own work already says

**An earlier study here did a task of this kind, and an ordinary classifier won.** [1,024 requests had to go to 64 destinations](../inkling_warp_v11/route/README.md), on another public set, CLINC150:

| Way | Right of 1,024 |
| --- | ---: |
| Ridge regression on Inkling's own states, outside the model | 998 |
| A reversible change of Inkling's output rows, which is no LoRA | 994 |
| The best LoRA, rank 64 | 981 |
| The best LoRA of rank 8 | 828 |

- **So the rival to beat is a small classifier on stock's states.** It reads the message once, as an adapter does, and writes nothing. An adapter can't expect to win on cost against it.
- **All ways there learned from 768 cases,** 512 for fitting and 256 for choosing settings. The candidate has about 10,000. Whether more cases favor changing the weights is open.
- **On the candidate's own messages** [two small LoRAs](../inkling_warp_v12/service/README.md) missed their targets, with 64 cases each and another task.

## The order

1. **[The count](../intents/COUNT.md),** without a model. It can stop the idea and can't earn training.
2. **A screen on the separate 32,** if the count passes, in the reviewer's order:
   - The three free rivals go first.
   - Then comes the cheapest complete way that uses stock Inkling. Every token that isn't kept from before is charged, also the reads that fit a classifier. At 30 right the idea stops.
   - Stock with a thought and the full classifier on stock's states come next.
3. **Training** only gets a plan after all of these, if they leave room, and against the best of them.

**What this audit doesn't show.** It says nothing against larger adapters, or against knowledge that is written down but too scattered to look up.
