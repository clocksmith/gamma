# A smaller Inkling 2 Mini, with the same answers?

**Draft of 2026-12-24. Nothing has been run on the model.** This is engineering beside the [goals](../GOALS.md), not one of them. The original weights file stays the base of every running and frozen test, and is never overwritten.

## What could be saved

The text model takes 18.88 GB. For each token it writes, it reads about 5.55 GB, because layers 6 to 17 run three times and each layer run uses 8 of 128 experts. These figures come from the sizes in the file's manifest ([room.py](room.py)). They are not measurements.

| Change | Size saved | Bytes read per token saved |
| --- | ---: | ---: |
| `experts`: layers 20 to 23 from MXFP8 to NVFP4, as in layers 0 to 19 | 1.91 GB, 10.1% | 2.2% |
| `attention`: attention matrices from BF16 to 4 bits (4.5 with scales) | 0.90 GB, 4.7% | 32.3% |
| `head`: output head from BF16 to 4 bits | 0.66 GB, 3.5% | 11.9% |
| `embedding`: from BF16 to 4 bits | 0.67 GB, 3.5% | about 0 |
| All four: 14.75 GB left | 4.13 GB, 21.9% | 46.4% |

**The experts make the model smaller. The attention matrices are what could make it faster.**

Fewer bytes don't promise the same share of time. In [timings of December 6](https://github.com/clocksmith/doppler/blob/7dffc424bd9f5bf8fdf866667edcee8a3845c8d2/reports/inkling-verification-20261206/README.md) on Jupiter, one token after a short prompt took 128 ms. Of that, 54 ms went on recording GPU commands, which no weight format changes.

## What is ready

[nvfp4.py](nvfp4.py) writes NVFP4 with the [published formula](https://docs.nvidia.com/deeplearning/transformer-engine/user-guide/features/low_precision_training/nvfp4/nvfp4.html). [Its test](test_nvfp4.py) unpacks 24 of the makers' own packed expert matrices (each expert has two), from layers 0, 6, 17 and 19, and packs them again. All 24 come back byte for byte. Five planted faults are caught.

On 12 expert matrices from layers 20 and 23, the formula changes the weights by 9.3% to 9.6% (root mean square, against their own size). Choosing the best scale for each block of 16 brings that to 8.6% to 8.7%. What this does to answers is not known yet.

## The test

1. **In memory, on the processor.** One process holds the original and swaps in one change at a time: `experts`, `attention`, `head`, then all of them. No new weights file is written. The original also runs twice, to show what changes with no change at all.
2. **Same text, next word.** Each version reads the same new text. We count how often its first choice differs from the original's, and how far its probabilities move. A version that is broken stops here.
3. **Same questions, right answers.** 128 questions that no earlier test used, marked at 32, 64 and 128. A version passes if it is at most 2 behind the original at each step.
4. **Only for a version that passes:** a separate converted copy with its own name and hashes, then time to first token, tokens a second, time per request, peak memory and size on the GPU, against the original on the same requests.

The questions, the text, the run code and the limit for step 2 are locked and pushed before the run. Somebody other than the author reviews them first.

**Order.** Tests of the goals go first on Jupiter's processor, and this uses the gaps. Step 4 waits until the graphics card is cleared for Inkling. It reset twice on December 24.

## Left out, and why

- **Loading experts ahead of time.** Our [earlier forecast](../inkling_warp_v15/TRAFFIC-RESULT.md) was right for about 31% of the bytes it would have loaded, where 75% was required. On Jupiter all experts fit, so nothing is loaded late. It matters only on machines that can't hold the model.
- **Fewer passes through layers 6 to 17.** With two passes instead of three, Inkling solved [2 of 16 functions instead of 16](../inkling_warp_v15/DEPTH-RESULT.md).
- **Guessing tokens from the prompt.** It gave the same answers but [missed its speed target](https://github.com/clocksmith/doppler/blob/7dffc424bd9f5bf8fdf866667edcee8a3845c8d2/reports/inkling-verification-20261206/README.md).
