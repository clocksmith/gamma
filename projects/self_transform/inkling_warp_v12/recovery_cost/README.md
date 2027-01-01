# The cost of leaving every merged weight unchanged

The earlier [recovery index](../narrow_merge/README.md) came within **1.19%** of the minimum conditional bit count before framing on all 30 observed states. The answer depends on the representation, the recorded displacements and the ordinary rounded outputs. Both alternatives below keep a single 42,467,328-byte array covering Inkling layers 11, 17 and 23.

| Active type | Minimum auxiliary field in whole bytes | Actual framed bytes | Largest excess in bytes |
|:--|--:|--:|--:|
| BF16 | 67,368 to 201,217 | 67,682 to 202,307 | 1,090 |
| FP16 | 3,366 to 10,105 | 3,427 to 10,250 | 145 |

The comparison matters for the claim about reversibility. A full copy of the original BF16 matrices is unnecessary for a conventional active result. Even the largest measured FP16 recovery index occupies less than 0.025% of that copy. The code that embeds bits in the live FP16 weights saves this index by changing some low bits. The index preserves the conventional values exactly. Neither alternative wins a quality or throughput comparison on this evidence. The same four factor files and 15 subsets underlie both rows. Some of those files failed their own language tests.

## What is minimized

Fix all rounded outputs and the exact displacements. The only remaining unknown at each coordinate is the original BF16 source. If coordinate i has nᵢ possible sources and an arbitrary selection across coordinates is allowed, exactly ∏ nᵢ input arrays are compatible with the delivered array. A fixed field of b bits distinguishes them only if 2ᵇ is at least this product. Enumerating the choices in mixed radix reaches equality in the corresponding ceiling bound. We compute b as the bit length of the product minus one **inside** the bit-length operation, with integer arithmetic. An observed collection of sources may have exploitable additional structure.

This bound assumes no side information about the original besides those outputs, displacements and the source alphabet. It is conditional on the observed output. It is **not** a lower bound against a decoder allowed a source hash as a hint, access to the checkpoint elsewhere, different output weights, dependencies between source values, or a probability model priced in expectation. Verification hashes did not enter the inverse. The practical code uses a whole number of bits per coordinate and three length fields with byte padding. The [argument](PLAN.doc.jsonl) bounds the bit penalty of this simple packing by a factor of 3/log₂(5) before framing, for any such alphabet.

## Independent check

[Predeclared test](PLAN.doc.jsonl) · [Frozen counter](https://github.com/clocksmith/gamma/tree/b697ec8a7fe5ee61651dbe3297eb6982c04e5574/projects/self_transform/inkling_warp_v12/recovery_cost) · [All states](TABLES.doc.jsonl) · [Histograms](sizes.json) · [Exact bit counts](cost.json)

The new counter uses the contiguous run of equal outcomes around the original value. It matched direct enumeration on 1,820,784 word applications and reproduced all 90 earlier output digests, collision counts, maximum cell sizes and stream lengths. The inverse does not need to know the original as a starting point. The previous codec locates the bounds from the observed rounded value. The counter and codec share the deterministic order for summing the four factors. No weight file or per-coordinate information is published here.

Run `WITH_TENSORS=1 bash verify.sh` for the complete enumeration checks and integer recount. With the pinned checkpoint and its original manifest, rerun the full arithmetic comparison locally. Keep the private pipe off disk.

```sh
set -o pipefail
python3 -B ../response/handoff.py --send "$MODEL" | bash run.sh --count | cmp - sizes.json
```
