# A plain cut with four directions left less error than every stack we fitted

**We fitted a stack of a shift, a turn and two sines to six real matrices from three adapters. A plain cut with about as many numbers was better on all six, by 2.2 to 14 points of the squared change.** This is about copying a change that is already trained. No model ran, and it doesn't test a stack trained on the job itself.

**Why we asked.** [An earlier stack](../../inkling_warp_v11/complex_lora/README.md) of this kind lost to a rounded plain cut on all 18 matrices. Its training left even a plain edit worse than where it started, so the loss may only have shown a weak fit. Here all the numbers are fitted together. The shift starts as the best cut with two directions, the turn and the sines start at small random values, and the plain cut stays an allowed answer. The turn moves each pair of weights, and each sine depends on the weights that the step before it left.

## The fitted stack

Percent of the squared change left out, so lower is better. Nothing is rounded. The stack has 13,188 numbers, three directions have 9,984 and four have 13,312.

| Adapter, matrix in block 12 | Plain, two | Plain, three | **Plain, four** | Stack, best fit | Stack, weights shuffled |
| --- | ---: | ---: | ---: | ---: | ---: |
| State tracking, key | 45.53 | 34.41 | **25.92** | 39.96 | 45.22 |
| State tracking, value | 19.30 | 13.63 | **10.48** | 17.56 | 17.27 |
| SQL, key | 48.94 | 39.15 | **34.60** | 39.04 | 43.47 |
| SQL, value | 26.66 | 21.26 | **17.51** | 21.19 | 23.76 |
| Verse, key | 29.42 | 20.31 | **14.29** | 24.69 | 20.23 |
| Verse, value | 8.96 | 5.17 | **2.91** | 5.14 | 6.98 |

**Three plain directions are already inside the stack.** Hold the turn at zero and the sines constant, and each sine step is a plain shift of half the columns. Set the right way, the two shifts are exactly the third direction. So three of the six real fits got stuck short of an answer that was there: they are 3.9 to 5.6 points worse than three directions. The other three beat it by 0.03 to 0.11.

**Used that way, the stack can't beat four plain directions.** The shift and the two constant steps together have rank four at most, and the plain cut is the best change of that rank. To do better, the turn or the sines would have to use the weights themselves. Our fits don't show that they did. Shuffled weights did better than the real ones on two of the six, but those fits also had other random starts, so the two columns can't say where a gain comes from. We didn't look into the fitted numbers.

**These are fits that we reached, not a limit on all stacks.** They are the best of up to four starts, two of them run long, for 278 to 677 evaluations and 637 in the middle. Two fits for state tracking were still improving near the end. Only key and value matrices of one block were tried.

## Two smaller checks, on five adapters

- **A neighbour's weight explains almost nothing.** After a 4-bit cut with two directions, each weight could also move by `r_i c_j` times its neighbour's weight. That held 0.06 to 0.51% of the change, averaged by adapter and kind of matrix, and 0.06 to 0.45% with shuffled weights. One more plain direction held more on all 160 matrices, by at least 9.88 times. Only adjacent pairs were tried.
- **The model's own directions don't make a LoRA cheaper to store.** Under a simple Gaussian model, knowing them saves up to 0.027 bits a number, before any overhead. `r2b4` spends 4. Random directions gave zero, and a planted link worth 0.015 bits was found. No file was built.

## What this leaves

**We stop spending on copying finished LoRAs with functions of the stored weights.** Every form we tried lost to a plain cut, here and [before](RESULT.md). That is a choice about effort, not proof that no such function exists.

**A stack trained on the job itself is still open,** since it needn't look like the LoRA. [The one trained that way](../../inkling_warp_v12/generation/README.md) got 8 of 8, and so did four examples, a LoRA of equal size and a separately trained edit without sines. Trying again needs a job where a LoRA clearly beats examples and programs. None of our adapters has shown that.

Code: [stack.py](stack.py), [own.py](own.py) and [own_read.py](own_read.py). Output: [the long fits](stack.txt), [the short ones](stack-short.txt) and the smaller checks, [read](own.txt) and [matrix by matrix](own-turn.json).
