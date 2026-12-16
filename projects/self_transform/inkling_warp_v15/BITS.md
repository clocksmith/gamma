# Keep the two visits and compress their instructions

**Can choosing between two shift levels per row keep a useful expert program below the project's original 512-byte target?** The [3,160-byte source](ORDERS-RESULT.md) was inconsistent in active retention. In the first order each [separate visit](HALF.md) at original strength has just failed to produce a valid function. Keep both receiving visits here. This is a different representation that can fail independently. No fitting or selector training.

## Exactly 496 bytes

Use the three previously selected logit tables. Decode with the same per-row power of two and 1.5 gain on both paths. For each of the 24 rows, describe 128 corrections in **19 bytes**. Store two signed 12-bit levels in units of 1/1024 and a 128-bit integer. Preserve natural expert order. The packet includes an eight-byte format header and SHA-256. The ordinary CPU evaluation expands 12,288 bytes of FP32 shifts plus temporary decoding objects. Remove the binding and discard the history. Require restored model and probe digests as in the [three-order comparison](ORDERS.md).

* Binary uses one choice bit per expert. Sort each row and search all 127 cuts for the two groups with minimum squared error. Set each level to its group's mean.
* Sparse permits exactly 30 coded experts and a fixed zero for the remaining 98. Search 31 ways to allocate the 30 changes to the two tails of the sorted row. Require the lower mean to be nonpositive and the upper mean nonnegative. For sorted zero-based indices j₁ through j₃₀, the subset number is the sum of binomial(jᵢ,i). There are binomial(128,30) choices. Their rank and 30 level bits fit in 127 bits. No external addresses are retained.

Test the least-squares settings and a version scaled back to the original squared norm per row before rounding levels. Round to nearest even. In all cases shift scores **before** the sigmoid for both choice and weighting. Input is the exact same fitted table. The four formats get no training steps. The underlying ordered fits still cost time.

## Decision

Only validation on the first order selects the encoding for all orders. Pick the lowest full answer loss on the same four validation functions, ties by binary before sparse and least squares before matching energy. Generate development functions from the single selected file. Require 12/16 native with 15/15 original facts to continue. Otherwise stop. If eligible apply the same chosen encoder to the other two fits without calibration. Require all three to pass, maximum spread two. Do not substitute other arms or use this familiar task for a capability win. Even a positive result would need inexpensive conventional quantized alternatives, compressed examples, code and new requests for any deployment claim.

Before running, require the subset codec to round-trip the extreme addresses and 10,000 seeded addresses. Reject one corrupt bit at each byte of all twelve files. Check BITS.sha256. Run python3 -Bu bits.py NEW_DIR [CHOSEN_INDEX] under the same Jupiter CPU controls. Omit the index for the first run. Allow six threads, 52 GiB peak RSS, 20 minutes and 3 MiB per invocation. Grade privately on Mars. Recount with python3 -B bits_report.py FIRST [REPEAT]. No reserve inputs.
