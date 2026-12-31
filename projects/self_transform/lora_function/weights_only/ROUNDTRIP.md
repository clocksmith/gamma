# An edit undoes itself bit for bit in float32, and rounding to the stored format would change most of it

**Both a plain cut and a sine edit came out of all 120 attention matrices without one wrong bit, undone from the edited weights and the edit alone.** This is about undo, not skill: no model ran, and the sine's coefficients are made up.

Three separate processes did it. The first opened the stored BF16 weights to float32 and wrote the edit in. The second read only the edited weights and the edit, and took it out. The third compared the bits with the stored weights, opened to float32 again. So nothing was restored from a saved copy.

| 120 matrices, 474,218,496 weights | Plain cut `r2b4` of state tracking #3 | Sine edit, two integer shears |
| --- | ---: | ---: |
| Matrices changed, then restored bit for bit | 120, 120 | 120, 120 |
| Weights moved | 443,646,751 | 340,729,114 |
| Left alone: off the 2⁻²³ grid, or their partner is | 205,241 | 410,414 |
| Could move, but the edit rounds to zero there | 30,366,504 | 133,078,968 |
| **Of all weights, equal to the original after rounding to BF16** | **81.5%** | 99.5% |
| Squared rounding error, over the squared change | 53% | 98% |

**Inkling is stored in BF16, with 8 significant bits, and for most weights this small edit falls below half a step there.** Under the plain cut that is about 80% of the weights that moved. The rounding error isn't the share of the edit that is lost, and we didn't measure what it does to an answer. Our runner opens the weights to float32 first. We tested an exact inverse only in float32. *Added 2026-12-31:* [exact undo inside BF16](BF16.md) works too, with a small record or with whole BF16 steps.

**What float32 costs, by arithmetic and not measured.** On a runner that keeps BF16 in memory, holding these 120 matrices as float32 instead takes 948 MB more, without workspace. The file is 484,264 bytes either way. In [our one comparison](../state/beside/RESULT.md) the cut kept beside the weights took 3,858,432 bytes of live tensors and the written-in form 966,528, on a runner that already uses float32.

**A diagnostic, not an inverse.** We also rounded the edited weights to BF16, subtracted the true change, which takes the originals to know, and rounded again. For the plain cut 0.36% of weights didn't come back, for the sine 0.09%. The sine wasn't recomputed from the rounded weights, so this says nothing about undoing the sine in BF16.

**What this doesn't show.** Whether the skill survives rounding to BF16. The sine column's rounding depends on the size that we made up. Only one machine was used. The sine edit uses whole numbers and a stored table, so it shouldn't depend on a machine's sine, but that wasn't tried.

Code: [roundtrip.py](roundtrip.py) with [its output](roundtrip.txt) and [tests](test_roundtrip.py). It refuses anything but finite float32 with an even width. In that output, "control" is the diagnostic above.
