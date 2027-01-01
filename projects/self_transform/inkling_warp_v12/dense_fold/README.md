# Two-byte storage when all 24 heads can change

**The 197,624-byte external recovery index fits inside the same active array without changing any effective integer.** All 16 subsets, 100 moves, 96 paired products and the original BF16 hashes agreed in an offline Mac run using the fixed [four development adapters](../float_merge/PLAN.doc.jsonl). The [plan](PLAN.doc.jsonl) and [independent hashes](expected.json) preceded the live writer. This tests weight storage. The adapters do not establish four useful skills.

## A range test supplies the extra bit

Consider an initial integer q and independent integer additions d₁ through d₄ at a single position. The smallest possible subset sum including q takes every negative term. The largest takes every positive term. This remains true when a packet is removed before other packets. Registration checks signed 16-bit bounds on every position. For a row with a span of 512 consecutive columns all of whose subset sums fit in [−16384, 16383], a signed 15-bit reading suffices throughout that span. There are six disjoint candidate spans per row. We choose at most one. A byte per row stores its number and the original row exponent.

In a marked span, bit 15 can carry one recovery bit while bits 0 through 14 represent the integer. Addition modulo 2¹⁵ depends only on those low bits. The proved range makes the signed representative unique. The implementation preserves the 512 high bits across ordinary integer addition using 64 bytes of scratch. The product uses sign extension from bit 14. No floating matrix or decoded row is materialized. A sign change cannot corrupt the extra bit. At the empty integer state we extract the bit stream, clear the markers, restore sign extension and apply the [BF16 preimage decoder](../integer_bridge/PROOF.doc.jsonl). The directory is required throughout. The source includes signed zero.

The proof assumes immutable factors, rounding rules, admitted subset and exclusive ownership. Bounds apply to the stored endpoints. No intermediate partial sum is exposed to readers. Changing the library requires fresh registration. Corruption poisons the live owner. Where the proof fails the caller must select a different representation before writing. The argument applies to fixed integer additions. The [complex programs](../inactive_heads/README.md) require separate bounds and an inverse in reverse order.

## What the check measured

The 216 blocks needed 1,573,311 bits and offered 3,429,376. The smallest unused capacity was 4,685 bits. We marked 3,178 of 6,912 rows. Within the marked spans 30,033 positions could cross zero over registered subsets. Bounds and [the alphabet tests](boundary.c) check sign changes even when the recovery bit disagrees with the sign.

| Quantity | Embedded | External index |
|---|---:|---:|
| BF16 or active weight bytes | 42,467,328 | 42,467,328 |
| Row descriptors | 6,912 | 6,912 |
| Index and block offsets | 0 | 196,756 + 868 |
| Registration, one Mac observation | 209.69 ms | 168.89 ms |
| Effective integer hashes checked against prior grid | 48 | 48 |
| Final original BF16 words restored | 21,233,664 | 21,233,664 |

Each method stores the same 1,032,192 bytes of factor data plus 192 file bytes. Hashes use 7,040 bytes and 17 expected 128-byte stamps. Per worker, proof scratch is a 262,152-byte tile. Entry and exit use a 4,100-byte stream. The embedded code also uses 32 exponent bytes per block during registration and boundary conversions, and a 64-byte flag record per active worker. These are explicit data sizes. Stack frames, machine code, allocator costs and measurement records are separate. The nominal 0.47% saving concerns the three matrices, not the whole checkpoint. More compact side encodings are possible.

## Check

Run `bash verify.sh` to verify commitments, input hashes, product and state summaries. Add `WITH_TENSORS=1` to compile and check boundary fixtures. Given the same local checkpoint, `MODEL=/path/to/weights bash replay.sh` rebuilds independent projected states and live products. No private model bytes appear in these receipts. See the [clock rules](CLOCK.doc.jsonl) for the distinct timings.
