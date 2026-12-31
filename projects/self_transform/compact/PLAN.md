# A smaller Inkling 2 Mini, with the same answers?

**Locked on 2026-12-24, before any version answered anything.** The hashes of the code, the questions, the texts and the 4-bit weights are in [made/](made/PINS.sha256). This is engineering beside the [goals](../README.md#project-goals), not one of them. The original weights file stays the base of every running and frozen test, and is never overwritten.

## What could be saved

The text model takes 18.88 GB. For each token it writes, it reads about 5.55 GB of weights, because layers 6 to 17 run three times and each layer run uses 8 of 128 experts. These figures come from the sizes in the file's manifest ([room.py](room.py)), and each is rounded on its own. They are not measurements.

| Change | Size saved | Bytes read per token saved |
| --- | ---: | ---: |
| `experts`: layers 20 to 23 from MXFP8 to NVFP4, as in layers 0 to 19 | 1.91 GB, 10.1% | 2.2% |
| `attention`: attention matrices from BF16 to 4 bits (4.5 with scales) | 0.90 GB, 4.7% | 32.3% |
| `head`: output head from BF16 to 4 bits | 0.66 GB, 3.5% | 11.9% |
| `embedding`: from BF16 to 4 bits | 0.67 GB, 3.5% | about 0 |
| All four: 14.75 GB left | 4.13 GB, 21.9% | 46.4% |

**The experts make the model smaller. The attention matrices are what could make it faster.**

Fewer bytes don't promise the same share of time. In [timings of December 6](https://github.com/clocksmith/doppler/blob/7dffc424bd9f5bf8fdf866667edcee8a3845c8d2/reports/inkling-verification-20261206/README.md) on Jupiter, the computer that runs Inkling for us, one token after a short prompt took 128 ms. Of that, 54 ms went on recording GPU commands, which no weight format changes.

## What is ready

**The experts.** [nvfp4.py](nvfp4.py) writes NVFP4 with the [published formula](https://docs.nvidia.com/deeplearning/transformer-engine/user-guide/features/low_precision_training/nvfp4/nvfp4.html). [Its test](test_nvfp4.py) unpacks 24 of the makers' own packed expert matrices (each expert has two), from layers 0, 6, 17 and 19, and packs them again. All 24 come back byte for byte. Five planted faults are caught.

On 12 expert matrices from layers 20 and 23, the formula changes the weights by 9.3% to 9.6% (root mean square, against their own size). Taking the best of 14 nearby scales for each block of 16 brings that to 8.6% to 8.7%, so [make_experts.py](make_experts.py) does that. What it does to answers is not known yet.

**The other matrices.** [make_dense.mjs](make_dense.mjs) uses Doppler's own Q4_K encoder, so the trial reads the bytes that a converted model would hold. The arithmetic is still the processor's, in 32 bits. Doppler's own 4-bit code for the GPU gets its test after a pass.

All 4-bit weights are made: 1,024 expert matrices, each changed by 8.6% to 8.7%, and 122 others, each changed by 7.1% to 7.6%. They stand beside the checkpoint in folders of their own. They are candidates, not a model.

## The trial

One process on Jupiter's processor holds the original and puts one version's weights in its place at a time ([smaller.py](smaller.py)). There are four versions: `experts`, `attention`, `head`, and `all`, which also has the 4-bit embedding. After each turn the original's own tensors go back, and a hash of its attention weights is compared at the end.

1. **The same text.** Every version reads 24 chats that the original wrote in [goal 4's round 1](../lora_function/quick/sql/RESULT.md), thoughts included ([pick_texts.py](pick_texts.py)). Wherever the original wrote a token, we compare the version's first choice with the original's, and how far the probabilities move. **A version whose first choice differs at more than 1 place in 10 is broken and stops here.** A planted fault has to cross that line, or the run stops.
2. **The same questions.** 128 questions about databases, answered without a thought. The versions take turns, 12 questions at a time. They come from 32 databases that no graded run of goals 1, 2 or 4 has asked about ([draw_questions.py](draw_questions.py)). Their order is random, so the first 32 and 64 are spread over the databases. They are marked by running the query.

**Practice first.** To find mistakes in the code, the same script first runs on 2 other chats and 12 questions from round 1. If a mistake has to be fixed, the fix and the new hashes are published before the trial. The limit, the rule, the texts and the questions stay.

**The rule** ([read_smaller.py](read_smaller.py)). A version passes if it is at most 2 right answers behind the original after 32, after 64 and after all 128 questions. That is what "match" means in goal 4.

**What a pass is worth.** With 128 questions, luck alone moves a version by a few answers. A pass says that no large loss showed. It doesn't show that there is none. The questions are of one kind and are answered without a thought, so step 1 is the only look at long thoughts.

**After a pass:** a separate converted copy with its own name and hashes. Then time to first token, tokens a second, time per request, peak memory and size on the GPU, against the original on the same requests. If `all` fails and a part passes, the parts that passed are tried together before anything is converted.

**Order.** Tests of the goals go first on Jupiter's processor, and this uses the gaps. Nothing runs on the graphics card until it is cleared for Inkling. It reset twice on December 24.

## Speed that needs no smaller weights

Another session read Doppler's code for us and ran nothing. By its reading, three changes would leave every answer as it is. They belong to Doppler's runtime, not to this trial.

- **Send work to the GPU while the rest is still being recorded.** Today the GPU waits until all of a token's 2,701 commands are recorded.
- **Pick the 8 experts of 128 on many lanes at once.** Today one lane does it, for about 9.5 of the 67.5 ms that a token spent on the GPU.
- **Drop 692 of the 2,701 commands**, which only move data.

The same timings showed attention getting slower with a longer text. Doppler replaced that kernel the next day, and nobody has measured it since.

## Left out, and why

- **Loading experts ahead of time.** Our [earlier forecast](../inkling_warp_v15/TRAFFIC-RESULT.md) was right for about 31% of the bytes it would have loaded, where 75% was required. On Jupiter all experts fit, so nothing is loaded late. It matters only on machines that can't hold the model.
- **Fewer passes through layers 6 to 17.** With two passes instead of three, Inkling solved [2 of 16 functions instead of 16](../inkling_warp_v15/DEPTH-RESULT.md).
- **Guessing tokens from the prompt.** It gave the same answers but [missed its speed target](https://github.com/clocksmith/doppler/blob/7dffc424bd9f5bf8fdf866667edcee8a3845c8d2/reports/inkling-verification-20261206/README.md).
