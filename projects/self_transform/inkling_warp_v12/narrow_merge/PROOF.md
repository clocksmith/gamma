# How the embedded inverse works

At each address the active set determines a displacement d, the sum of the specified low-rank updates. The decoder also knows the destination format. Let f take a source BF16 bit string from the 32,514 words of magnitude at most one to the ordinary rounded sum, computed in FP32 and rounded once to the destination format. For d equal to either signed zero convert the starting number directly. At rest the identity always uses the original BF16 words. When an edit is active, an FP16 site uses that format for every address, including zero displacements.

Order the sources by value with negative zero before positive zero. The map f is nondecreasing in this total order under round to nearest with ties to even. Addition at a fixed nonzero d, rounding and conversion each preserve order. Negative zeros obtained by rounding from below precede positive zeros. Around exact cancellation, the zero from nonzero equal opposites is positive under these conventions. For d zero the direct conversion also preserves order.

### The coding rule

For a given output code y let its cell be its two adjacent codes obtained with the last bit cleared and set. These two always have the same sign and exponent. Call y a donor if **the union of the two entire sets of possible sources has cardinality one**. This test depends on the cell only and survives changing its last bit. The unique possible source can still be computed if the observed code individually has no preimage.

At every position outside a donor cell let n be the number of possible sources of the exact output y. It is positive on a valid encoding. Rank the original word in source order within those n. Send its zero-based index, least significant bit first, using the smallest b with 2^b at least n. Singletons send no bits. Concatenate these fields in column order independently for every row. Use the first b_total donors in the same order to hold those bits. Leave unused donors at the ordinary result. Refuse a row without room. No donor index list, row length or dictionary is needed by the inverse.

### Inverse

The decoder can reconstruct **exactly the same donor positions** since it sees the same cells. Non-donors are unmodified. Their field widths and order are therefore also known. Read those bits, reject out-of-range fields, and recover every non-donor from its preimage. Restore every donor from the unique source of its cell. Reject any modification of the unused donors. The decoder recomputes the required displacements from immutable factors, including their accumulation order.

This is an injection of the accepted source rows into a set of floating-point rows, with an inverse on that image. No assumption that every row is accepted is justified. For example, identical inputs colliding on a large displacement can require multiple bits apiece and offer no carriers at all. A full unchanged code alphabet cannot represent all such source rows at a single requested target. The row condition is sufficient for this particular code, not an information-theoretic limit on every code. The embedded bits are information about the source. The claim concerns **external** backup storage. The code is unrelated to hiding the existence of a message. A relevant precedent for reversible storage in quantized weights is [quantization index modulation in compressed networks](https://ieeexplore.ieee.org/abstract/document/11249165).

### Transitions and validation

For known active sets S and T write D_S for decoding one row and F_T for installing one row. The change is F_T following D_S. Since D_T cancels F_T on all accepted rows, any valid sequence from the same source ending in T agrees word for word with installation of T alone. Decoding the last set returns the original BF16 words. This identity assumes unchanged arithmetic, packets and source. It does not assert commutativity of successive floating-point adds. Verification needs an independent hash of the expected destination. A different valid code can pass a membership test.

For a one-buffer operation, first require exclusive access and preflight every row of the affected sites before committing any. Then repeat the row computation using the same immutable factors. Bounded row scratch containing decoded inputs is charged as workspace. No source-dependent state may survive there between requests. A failed post-write digest means a broken run, not a promise of crash atomicity. Changing the floating-point type in a runtime that holds a separate materialized view would invalidate the two-byte claim for that runtime.
