# Reproducing the decision rank

The archived input vectors are the [nearest-neighbor training payload](../bithead/runs/nearest.bin). The 64 row IDs follow the [assignment](../bithead/panel.json). The [frozen question](PLAN.md) and [algebraic argument](PROOF.md) preceded inspection of this minor or the search for triples. The choice to study fitting rank followed inspection of the reported development results. This is a finite, deterministic calculation on that matrix. It has no statistical claim.

With Python 3.10+ and NumPy, run from this directory.

```sh
bash verify.sh
```

This checks the files and synthetic cases, regenerates the upper witness, runs an independent modular inverse check and verifies all strict comparisons, labels and disjointness **as supplied**. The stored triples include only the nine raw scores needed to check each obstruction. Confirming that those scores came from the unchanged head requires separately provisioned Inkling 2 Mini tensors.

```sh
MODEL=/path/to/inkling-2-mini-text-bf16-af32 WITH_CHECKPOINT=1 bash verify.sh
```

The two head readers agree on the raw bytes and use distinct approaches. One splits mantissas into signed 19-bit limbs at a common scale. Each partial dot is an integer of magnitude below 2^53, so matrix multiplication in double precision gives exact results. The other treats every FP32 input as an integer times 2^−149 and every BF16 observation as an integer times 2^−133. It evaluates 32,768 complete inner products in arbitrary precision and compares both the displayed operands and a SHA-256 commitment to **all** scores in row-major order, signed little-endian 32-byte integers in the units given by lower.json.

For the original process layout use an empty directory and set STUDY to the absolute projects/self_transform directory, FIRST to the bithead directory and MODEL as above. The lock includes the actual source of both readers.

```sh
bash "$STUDY"/inkling_warp_v11/decision_rank/stage.sh
timeout 5m bash start.sh
```

The recovery of an inverse modulo 65,521 suffices to prove that a dyadic minor is nonsingular. It is not a numerical inverse for use with a model. The reader checks a modified entry even when the local witness checksum has been updated. The lower proof only needs the strict inequalities. No optimizer training or fresh prompts enter either bound.
