# Three-arm matched-state proposer decomposition on handwritten digits

Follow-up 3x2 crossed study decomposing the two-arm contrast in [`../writer_digits_matched/`](../writer_digits_matched/) by adding an intermediate arm that freezes the already-learned proposer at the fork (`frozen_learned`) alongside `identity` and `evolving`, crossed with resetting or retaining outer momentum (`reset`, `retain`) across 48 fresh, disjoint `uint32` training seeds (`PILOT = 1487215`, disjoint from all 48 seeds in `../writer_digits_matched/holdout.json`). Reuses the official writer-disjoint UCI `optdigits.tes` split (1,797 samples from 13 unseen writers) on the same host as a sequential follow-up.

## Headline results (48 fresh seeds)

- **Naive continuation (`static_parent -> evolving_retain`):** `+25.98%` (`[+25.07%, +26.74%]`, `48/48` wins).
- **Already-learned fork proposer vs. identity (`identity -> frozen_learned`):** `+0.49%` (`[+0.08%, +1.22%]`, `33/48`, Holm `p = 0.0133`) with reset momentum; `-0.16%` (`[-1.18%, +0.72%]`, `22/48`, Holm `p = 0.765`) with retained momentum. Both intervals fall strictly inside `[-2%, +2%]`.
- **Ongoing evolution vs. frozen learned (`frozen_learned -> evolving`):** `-0.05%` (`[-0.38%, +0.56%]`, `23/48`, Holm `p = 1.000`) with reset momentum; `-0.22%` (`[-0.82%, +0.30%]`, `21/48`, Holm `p = 1.000`) with retained momentum. Both intervals fall strictly inside `[-2%, +2%]`.
- **Replication (`identity -> evolving`):** `+0.50%` (`[-0.21%, +1.15%]`, `31/48`, Holm `p = 0.0595`) with reset; `-0.52%` (`[-1.80%, +0.73%]`, `20/48`, Holm `p = 0.903`) with retain. Both intervals fall strictly inside `[-2%, +2%]`.
- **Conventional controls vs. `evolving_retain`:** Tuned Adam (`0.1`) won `48/48` (`-10.77%`, `[-12.40%, -9.82%]`); tuned SGD (`3.0`) won `48/48` (`-5.46%`, `[-6.98%, -4.57%]`); tuned L-BFGS (`1.0`) `-2.09%` (`[-4.17%, +1.29%]`, `19/48`).

## Offline verification

```sh
shasum -a 256 -c FREEZE.sha256
shasum -a 256 -c SHA256SUMS
OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 \
  python3 score_confirm.py results/models.npz holdout.json data/optdigits.tes results/ledger.json replay.json
```

Dataset credit: E. Alpaydin and C. Kaynak (1998), *Optical Recognition of Handwritten Digits*, UCI Machine Learning Repository ([DOI: 10.24432/C50P49](https://doi.org/10.24432/C50P49), CC BY 4.0).
