# A wider exact range costs numerical accuracy

The 2⁻²³ center step need not change. Reducing the carried fraction to **one bit** lets every valid three-program stack of the tested type fit the FP32 representation on these Inkling projections. The [sufficient bound](BOUND.doc.jsonl) starts from the observed BF16 maximum of 0.59375. It does not apply to all finite FP32 numbers. Three bits suffice for every single such program. Both shorter widths surpassed the [old skip rule](../residues/README.md) on the two predeclared weight errors. Seven bits were much more accurate on the actual edits, which already fit their tighter limit.

## Adversarial trials

We [fixed the questions](https://github.com/clocksmith/gamma/blob/62b19c8c43f03cb3c5cae3fdde0569fd1c9af285/projects/self_transform/inkling_warp_v12/range/PLAN.md) after seeing the seven-bit stress results. We kept the reverse assignment, included both partner signs at each of three observed maxima and interchanged the roles in each pair. There were 12 settings and 32,768 eligible BF16 sources, with 26,624 below 2⁻²³ including both zeros. These are enumerated patterns, not random experimental units.

| Fraction bits | Fractional limit | BF16 exceptions reassigned | Worst instruction accepted and reversed / 319,488 tiny inputs | Large chain through removal and return / 319,488 tiny inputs |
|---:|---:|---:|---:|---:|
| 7 | 1/64 | 26,369 | 12 | 12 |
| 3 | 1/4 | 27,393 | 319,488 | 319,488 |
| 1 | 1 | 27,905 | 319,488 | 319,488 |

The seven-bit cases in the last columns are +0 in the 12 settings. The maximization over the allowed phase, two waves and shift is repeated for each starting center. No two different choices of program are required to be jointly injective. The maximum attained by a tiny member in one program ranged up to 0.212600 in center units divided by 2²³. For every **fixed** instruction the test verifies injectivity on accepted pairs, opposite crossings of zero, the signed half tie and equality of every FP32 return word against the BF16 expansion. The independent integer calculation uses the whole byte range of turns. For a wave acting on the first coordinate, only endpoint gains can maximize its absolute final value. For the second coordinate, retain every first-wave gain whenever the wave bound of 32,768 units could improve the best unmodulated candidate. All seven-bit maxima agree with the earlier full search.

The moderate ABC chain finished for all 393,216 pairs at each width. The large chain uses upper, lower and limit from the [fixed list](../stress/stress.py). For each shorter width it returned 392,937 of 393,216 pairs. The remaining 279 failures are outside the tiny test. This broader sweep includes values approaching magnitude 2. The procedure checks each inverse and removes the first program by five operations, comparing the output to independently installing the other two. A boundary failure at the last pair of the third matrix left the entire bank and its menu untouched. No rejected command counts as an exact round trip.

## Actual weight error

The denominator is the norm of that program's intended update. A is the sibling edit. Q is the two-bit adapter. Their targets differ and are defined in the [first experiment](../residues/PLAN.doc.jsonl). These are measurements before the projection matmul.

| Convention | A relative error | Q relative error | A maximum entry error | Q maximum entry error |
|---|---:|---:|---:|---:|
| Original skip rule | 2.266884% | 2.233704% | — | — |
| One bit | 1.957574% | 2.233397% | 1.676 × 10⁻³ | 3.727 × 10⁻⁴ |
| Three bits | 0.295017% | 0.779516% | 2.458 × 10⁻⁴ | 1.344 × 10⁻⁴ |
| Seven bits | 0.002516% | 0.017780% | 1.314 × 10⁻⁵ | 1.223 × 10⁻⁶ |

The one-bit reduction for Q is just 0.000307 percentage points. Restoring every addressed bit and moving every available word do not imply a faithful change. A sparse set of spare codes pushes some very small coordinates far enough from zero to change both their effective center and their partner's response. Some movement between two occupied slots barely changes the rendered magnitude.

Across 21,233,664 genuine projection weights, including 10,444 previously excluded words, the old eligible destinations stayed identical on A and Q. Each convention completed 22 changes with the [same writer](../residues/site_runtime.py), including a five-operation removal. All hashes agreed with the separate tiled calculations. Seven-bit images matched the earlier run. No application stored a clean weight copy for its inverse. The numerical checker uses temporary arrays, including the 84,934,656 bytes of live FP32 storage, and discards its reference tiles before installation. The compiled width and reverse assignment must be known to both directions. The C decoder stores no table of reassigned words and uses the same 2,048-byte harmonic table. These runs do not supply end-to-end switching times, model logits or a superiority claim for a complex function.

## Replay

Run `bash verify.sh` for a standard-library audit and `WITH_TENSORS=1 bash verify.sh` to compile the three C versions and repeat the adversarial sweep. The numerical tests require the dependencies of the [previous sweep](../stress/README.md). Use a little-endian system. For the checkpoint run set MODEL to the pinned Inkling archive and use a new output name.

~~~sh
set -o pipefail
python3 -B ../response/handoff.py --send "$MODEL" | bash run.sh --weights > replay.jsonl
cmp replay.jsonl matrices.jsonl
~~~

The [trials](trials.json), [matrix records](matrices.jsonl) and [audit](verdict.json) distinguish refusal, storage equality and movement fidelity. Hashes and integer counts must agree exactly. Use the original floating reduction implementation for byte-identical reports.
