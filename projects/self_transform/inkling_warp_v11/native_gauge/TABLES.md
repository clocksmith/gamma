# An ordinary native merge with all rank factors resident

[Pinned release](https://huggingface.co/Chris0105/Inkling-2-Mini-AntiLoop-LoRA/tree/a530cd43104fd80b6759d48cd582a4430c3810ee). The same 34,996,224 BF16 factor bytes and 1,245,708,288 active model bytes are present in every arm. The model is the 120 converted binary16 projections. Other checkpoint weights are unused. The reference changed 529,750,106 model words. Subtraction missed 1,699,649 originals. Nearest eligible origin missed 1,734.

There are 3,414 ambiguous cells. The full preimage product requires 3,440 bits, or 430 bytes with a single final pad. Independent byte streams per matrix require 484 bytes. The information still exists inside the program even with zero added persistent bytes.

## Which choices can carry every possible origin?

The second and third columns give integer floors of log₂ capacities. The fourth counts matrices sufficient by themselves. The last uses the full product across all sites without intermediate padding. Each rank has 32 components. The reflection row is an upper bound allowing both determinant signs.

| Choice | One / bits | Pooled / bits | Locally sufficient /120 | Whole model |
| --- | ---: | ---: | ---: | ---: |
| dyadic | 160 | 19,200 | 119 | yes |
| fixed_turns | 32 | 3,840 | 83 | yes |
| perm | 117 | 14,119 | 116 | yes |
| reflections | 149 | 17,959 | 119 | yes |
| signs | 32 | 3,840 | 83 | yes |
| turn | 148 | 17,839 | 119 | yes |

## Full installation and return

Times are seconds for the whole set in a single exclusive CPU run. Both directions include preflight, writing and state verification. The extra arithmetic audit independently multiplies the changed factors in their actual order. The discrepancy count compares that double product to the same factors in canonical order. The operations column counts component swaps, quarter turns or component rescalings at installation, depending on the method.

| Method | Restored | Factors changed | Index B | Operations | Product mismatches | Install | Undo | Both | Extra audit |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| external | 120 | 0 | 430 | 0 | 0 | 49.09 | 61.07 | 110.16 | 36.82 |
| perm | 120 | 30 | 0 | 829 | 1 | 47.26 | 61.03 | 108.29 | 36.17 |
| turn | 120 | 24 | 0 | 1014 | 0 | 47.25 | 61.10 | 108.35 | 36.12 |
| dyadic | 120 | 22 | 0 | 671 | 0 | 47.16 | 61.03 | 108.19 | 36.20 |

Resource costs include the following checks. The prototype is for uninterrupted writes under exclusive access. Every successful arm must also return every canonical factor bit.

Data acquisition and checked ingestion took 1145.26 seconds including 19.86 for the adapter. The separate original-order and canonical-order comparison with exact interval checks took 69.21 seconds. Total measured time was 1796.69 seconds. Peak RSS was 1,713,176,576 bytes, including the input conversions, libraries, tile workspace, verification and index arithmetic.

| Method | Move | Preparation | Starting check | Preflight | Model write | Factor write | Ending check |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| external | install | 0.4649 | 0.4620 | 23.9355 | 24.2230 | 0.0001 | 0.4668 |
| external | undo | 0.0000 | 0.4498 | 30.0907 | 30.0911 | 0.0001 | 0.4419 |
| perm | install | 0.4413 | 0.4435 | 23.2564 | 23.1143 | 0.0054 | 0.4413 |
| perm | undo | 0.0000 | 0.4440 | 30.1449 | 29.9940 | 0.0055 | 0.4413 |
| turn | install | 0.4411 | 0.4436 | 23.2634 | 23.0944 | 0.0088 | 0.4416 |
| turn | undo | 0.0000 | 0.4439 | 30.1792 | 30.0241 | 0.0088 | 0.4415 |
| dyadic | install | 0.4906 | 0.4451 | 23.1939 | 23.0643 | 0.0202 | 0.4414 |
| dyadic | undo | 0.0000 | 0.4447 | 30.1247 | 29.9951 | 0.0203 | 0.4417 |

## Width of the inverse by layer and projection

Bits for an independent index in each matrix, rounded up. Pooling the exact cardinalities avoids intermediate rounding.

| Layer | Key | Output gate | Output | Query | Value |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0 | 7 | 8 | 15 | 9 | 2 |
| 1 | 2 | 7 | 8 | 7 | 6 |
| 2 | 3 | 6 | 19 | 9 | 2 |
| 3 | 5 | 12 | 11 | 9 | 6 |
| 4 | 2 | 15 | 16 | 5 | 6 |
| 5 | 6 | 21 | 15 | 18 | 2 |
| 6 | 2 | 17 | 17 | 9 | 6 |
| 7 | 5 | 11 | 11 | 10 | 5 |
| 8 | 3 | 11 | 12 | 10 | 4 |
| 9 | 0 | 9 | 20 | 10 | 8 |
| 10 | 3 | 20 | 52 | 9 | 5 |
| 11 | 2 | 22 | 50 | 39 | 27 |
| 12 | 2 | 29 | 132 | 8 | 47 |
| 13 | 8 | 57 | 48 | 41 | 31 |
| 14 | 1 | 45 | 95 | 26 | 41 |
| 15 | 2 | 38 | 141 | 25 | 41 |
| 16 | 6 | 54 | 180 | 19 | 71 |
| 17 | 23 | 50 | 116 | 88 | 69 |
| 18 | 10 | 46 | 71 | 57 | 41 |
| 19 | 4 | 41 | 31 | 30 | 32 |
| 20 | 3 | 24 | 58 | 30 | 37 |
| 21 | 4 | 32 | 102 | 51 | 47 |
| 22 | 7 | 54 | 91 | 48 | 28 |
| 23 | 15 | 39 | 143 | 54 | 12 |

## Multiplicity of each ambiguous cell

| Possible initial values | Cells |
| --- | ---: |
| 2 | 3384 |
| 3 | 10 |
| 4 | 20 |
