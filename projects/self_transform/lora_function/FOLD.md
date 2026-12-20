North-star link: [G4](../GOALS.md#g4-specialization) asks whether a nonlinear change can hold a specialist better than translation at the same size. Curves on [single stored weights](RESULT.md) have not. This puts the nonlinearity on the activations, as a [fold](../FOLDING.md).
Headroom check: at 612 bytes translation kept [7 of 15 repairs](RESULT.md) when copied from a trained edit. Here it is trained on the task at that size, so it may do better. If it keeps 13 or more in both runs there is no room, and the test says nothing about folds.

# Does a nonlinear link between passes beat translation at 612 bytes?

Translation reads one number from each token, `c = g·x`, and adds `a c r` to the values. [fold.py](fold.py) also lets a block use `s`, the same reading from an earlier call: the same block one pass back in the second and third pass, otherwise the block before. The first block has no source, so `s = 0`.

| Arm | Added to the values, along `r` | What it shows |
| --- | --- | --- |
| `plain` | `a c` | Translation |
| `linear` | `a c + b s` | A link with no nonlinearity |
| **`fold`** | `a c + b s tanh(k c)` | The earlier reading, turned up, down or around by the current one |
| `scrambled` | as `fold`, with `s` read through shuffled `g` | Whether the right earlier signal matters |
| `local` | `a c + b c tanh(k c)` | The same curve with no link |

**Equal size and training.** Every file is 612 bytes: one sign per entry of `r` and `g`, shared by blocks 6 to 23, and two numbers per block. `plain` carries `b` unused. All arms start from the same translation, ST14's fit to the specialist's activations, made before any training on answers, at full strength with `b = 0`. So they start identical. `k` is one over the typical size of `c` at the start. `scrambled` gets one more number to match the size of its signal.

**Training.** ST14's 16 requests, loss on the answer, 24 updates of two, ST14's step sizes. Of the checkpoints at 8, 16 and 24, the lowest loss on the four validation requests wins. Every arm is trained twice, with two different orders of the requests. No other setting is searched.

**Rule.** Count repairs kept, of the 15 the trained edit makes, summed over both runs, so out of 30.

- **The fold leads** if it keeps at least 4 more than each other arm, more than `plain` in both runs, and at least 14 of 15 facts in both.
- **Translation is enough** if `plain` keeps as many as the fold or more.
- Anything else is inconclusive. `plain` at 13 or more in both runs is also inconclusive.

Outputs are hashed and pushed before [grading](fold_grade.py).

**What this cannot show.** The 16 Hemlock requests have been graded many times and four examples solve all of them, so this is about mechanism and not usefulness. Two runs give a lead worth repeating, not proof. The fold is a small addition while the model runs, not a change to stored weights. Undo removes it. It keeps one number per token until the next call that reads it.

**Seen before freezing.** A trial of three arms with 8 updates each checked that training, answering and undo work on the real model. It answered only the four validation requests, and nobody graded them. It did print validation losses: 0.412 for `plain`, 0.406 for `scrambled`, 0.368 for `fold`. Settings, arms and rule did not change after it.
