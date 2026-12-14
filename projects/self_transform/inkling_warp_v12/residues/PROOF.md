# A lossless change of coordinates for small BF16 weights

The general issue is simple. Suppose a program adds a particular fixed real shift to every weight in a given class, rounding only once when storing the answer. If two distinct source words then have the same output word, an inverse given just that output and the common shift cannot always work. The same applies if those words are x-coordinates paired with identical y-coordinates and the outputs of the pair coincide. The following construction gives up exact realization of some movements to preserve distinguishability. It does **not** require that the real ideal update be representable.

## Scalar representation

Write G = 2²³, F = 128 G and L = 2²⁴. Let a code consist of signed integers (n,r) with

    −L < n < L,   −64 ≤ r ≤ 63,   and   r = 0 or |128 n + r| < L.

Its numerical value before permutation is k/F, where k = 128 n + r. At r = 0 it is n/G. All these numbers have an exact FP32 representation and each has a unique code, since floor((k + 64)/128) = n. Zero here has a positive sign.

Every BF16 source word in (−2,2) that has an exact code keeps that code. Consider the remaining positive magnitudes. At k ≥ 128 the BF16 step in fine ticks is an integer. At k ≥ L the step is a multiple of 128, so the wider coarse domain still works. Below 128 fine ticks there are 0x3400 − 1 positive BF16 words. Exactly 127 of them fall on positive integer ticks. This leaves M = 13,184 exceptional positive magnitudes, their negatives and the word for negative zero.

For each sign, take spare codes among magnitudes k = 1,…,16383 for which k/F is not a BF16 number. There are 15,360 such codes. For example, up to 256 all integer magnitudes are BF16. In a bin 2ᵖ ≤ k < 2ᵖ⁺¹ with 8 ≤ p ≤ 13 the BF16 grid spacing is 2ᵖ⁻⁷. Hence there are 128 BF16 magnitudes per bin. The number of spare codes up to and including k there is

    k − 128 (p − 7) − floor(k / 2^(p−7)).

The M-th spare code is 14,173 and the (M+1)-th is 14,174. Assign the first M positive slots to the M positive exceptions. On the negative side put negative zero first, then use the next M slots. We try both increasing and decreasing orders of the nonzero magnitudes. The algorithm in [residue.c](residue.c) computes ranks directly or by binary search. It stores no list of exceptional positions.

At the storage interface, **swap** each exception word and its spare code word. An active code renders its BF16 exception if reserved. The displaced FP32 spelling of a reserved slot becomes invalid at the interface. The permutation P is a disjoint union of transpositions on FP32 bit patterns. Therefore it preserves distinctions including the signs of zero. On the underlying integer code domain, encode and render are mutually inverse. The storage domain includes all original BF16 words in the stated interval, plus many additional FP32 values. It excludes some finite FP32 values. This is a claim about BF16 checkpoint words expanded exactly into FP32 buffers.

## A bound for this class of assignments

Minimize the worst absolute change of scalar coordinates in fine ticks, preserving each source sign and leaving already representable source words fixed. The slots must be non-BF16 codes. There are M+1 negative exceptions including negative zero. At least one must get a magnitude at least 14,174. The largest exceptional source magnitude is 127.5. Thus the worst displacement is at least 14,046.5 fine ticks.

The increasing assignment attains this bound. Its assigned slots grow by at least one tick between consecutive exceptions of a given sign. Source gaps are at most one tick, since the BF16 spacing below 128 ticks is at most a half tick and removal of an exact integer tick combines at most two gaps. Slot magnitude always exceeds source magnitude. Thus the maximum difference occurs at the last negative magnitude. The positive list has one fewer slot and ends no further away. Decreasing order, still keeping negative zero first, costs less than 1% more in this worst case. [Exact rational enumeration](enumerate_codes.py) checks the inequalities and both assignments. An allocation allowed to move the ordinary codes, change the grid, depend on which checkpoint words occur or mix signs need not obey this bound.

This is a minimax result for **encoding**, not for the error of the overall edit. A translation by an integer center increment has scalar error at most twice the encoding bound for its assignment, relative to the intended discrete displacement. This follows by bounding the changes at entry and exit separately. A coupled program can also change its partner's center or table index. Its error is measured directly. The order minimizing the encoding bound need not minimize a sum of squares on a particular checkpoint.

## Why the inverse works

Decode each addressed word, preserve r, and operate on the centers n by additions conditioned only on a distinct unchanged coordinate, or by fixed integer shifts. Every such step reverses by subtracting the identical integer, including any rounding and lookup. Reverse the order for a sequence. Require all centers and remainders at every specialist boundary to remain in the code domain. On successful paths the inverse encounters the same admissible boundaries in reverse. It recovers the same center and remainder before rendering the starting word. The raw coordinate permutation appears at entry and exit of each physical application, so it cancels between composed transforms.

For example, after A,B,C remove A by undoing C, B and A, then applying B and C. Even when AB differs from BA, this equals direct BC **if all traversed states are admissible**. An overflow in BC can veto this removal. This is a partial bijection on accepted inputs and their images, with an unconditional return path to the previous state. It is not a total permutation of every FP32 model under arbitrary programs.

The [single-writer wrapper](site_runtime.py) validates the buffers and scans the entire transition on all three sites before writing. The guarantee requires unchanged memory and instructions between scans. It does not cover concurrent outside writers or process failure mid-commit. The native [bit-pattern tests](codes.json) check all 65,536 inputs against independent enumeration, plus tag misuse and range boundaries. The [negative controls](test.json) also test a rejected intermediate state and compare storage before and after rejection.
