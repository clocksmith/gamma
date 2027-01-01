# Does the apparent improvement survive a matched training budget?

On 48 paired seeds, the evolving rule with retained history reduced median loss by 25.97% relative to the untouched parent. With the same training work and the same starting state, its median reduction relative to the fixed update rule was +0.35% when history was reset and −1.19% when retained. The corresponding intervals were [−0.62%, +1.29%] and [−2.10%, −0.43%]. Both upper bounds exclude a 2% benefit on the prespecified estimand. Full equivalence within ±2% failed for retained history. Tuned Adam had lower loss than evolving-retain on every seed. These are seed-level comparisons on one writer-disjoint dataset. See the [frozen design](PROTOCOL.doc.jsonl), [scoring rule](SCORE-FREEZE.doc.jsonl) and [per-seed results](results/independent-score.json).

## Offline verification

From this directory, with Python 3 and NumPy installed, use a new output pathname. These commands read the archived weights and held-out data without training or making network requests.

```sh
shasum -a 256 -c SHA256SUMS
OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 OMP_NUM_THREADS=1 python3 score_confirm.py results/models.npz holdout.json data/optdigits.tes results/ledger.json replay.json
```

The score file contains every seed's losses, comparative effects, intervals, decision bits and a weight hash. On the original host the replay was byte-identical. Last-bit variation across math libraries is possible. The original run used NumPy 2.2.3, one BLAS thread, 3.34 seconds and zero API spend. To reproduce training with a new output directory:

```sh
OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 OMP_NUM_THREADS=1 python3 build.py --train data/optdigits.tra --seeds train-seeds.json --output reproduced
```

The builder, holdout author and scorer were separate agent sessions. The holdout author received the task and UCI split, without the manuscript, implementation, development examples or outputs, and fixed its seeds and inputs in private commit f2ef6fb before training. The seed rule takes the first four bytes (big-endian) of SHA-256 of the UTF-8 string `optdigits-holdout-v1:<test SHA-256>:<zero-based counter>`, skipping pilot seeds 0–7 and repeats. The scorer committed before the builder received seeds. Both ran on the same physical machine. The training subprocess had the training file and seed list, with network and held-out data access denied. An initial sandbox policy prevented interpreter startup and created no training output. One training execution produced the saved weights.

The two official split files are unmodified. Dataset credit: E. Alpaydin and C. Kaynak (1998), *Optical Recognition of Handwritten Digits*, UCI Machine Learning Repository. The training and test writers are disjoint (30 and 13 people). [Dataset and license](https://doi.org/10.24432/C50P49) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
