# Undo on the original half-precision projection

On Jupiter, all nine edits restored their original 14,155,776-byte FP16 matrices with no recovery stream. These are three attention output projections, each edited separately with the three archived rank-four LoRAs from the [earlier decision-list study](../../inkling_warp_v10/README.md). Of 63,700,992 weight applications, 58,729,237 changed. The worst relative error in the intended weight change was 7.574%, inside the 10% bound. An independent calculation reproduced all nine merged FP16 hashes. This is a file-level check. We have no answer-quality or switching-speed result here.

[Measurements](TABLES.md) · [Initial hypothesis](PLAN.md) · [Correction](FIX.md) · [Stronger comparison](SIDECAR.md) · [Reproduction](REPLAY.md)

## Why this works on these bytes

Inkling stored the three projections in BF16. Loading them into FP16 leaves 8,704 possible finite input words, including two representations of zero. The deployed half-precision buffer has 63,488 finite words available. An order-preserving injection can move the smaller input alphabet inside the larger one. A monotone permutation of the entire finite FP16 set would be the identity. Our map rejects starting words outside the promoted alphabet. It cannot recover any information lost before the initial conversion to FP16.

The first formula collided at 4,032 adjacent pairs. For example, source words 0x01fe and 0x0200 produced the same 0x0802 when the shift was 0x0605. Reserving one extra code after the predecessor removed those collisions. [Independent integer arithmetic](verify_half.py), the [scalar kernel](promoted.h) and a [NumPy reference](strict.py) produced the same 115,876,352 mapped words for all nonnegative shifts through 0.25. A negative shift reflects both signs. Including that symmetry gives 231,744,000 source and shift combinations. The C test checked every inverse and rejected 729,339,392 finite words outside the images for nonnegative shifts.

Each pass computes four factor products per weight in double precision. It rounds their sum to a half-precision shift and reserves ordered cells near that shift. It checks the entire matrix before writing. Undo rereads the same factors, reconstructs the source and checks that the candidate encodes into the observed cell. Its membership test cannot authenticate the choice of adapter. The recorded factors and base hashes are required for a trusted replay. The file experiment runs one single writer. It does not provide crash recovery, arbitrary chaining or live inference.

## A stronger comparator changes the interpretation

Ordinary half-precision addition followed by subtraction with the **unrounded** real displacement left 268,976 words changed. Rounding the subtraction result to the nearest eligible start reduced that to 544. An alternative kept the ordinary merged values and stored an index only where the inverse was ambiguous. It restored every byte with **19 to 25 extra bytes per projection**, including an eight-byte length. Each index stream depends on the original data and counts as recovery information. Both sides still need the 86,016-byte factor slice for each matrix.

Thus a comparison only to saving a 14.16 MB original matrix would exaggerate our advantage. The injection saves a small stream here, changes 699,182 merged entries relative to ordinary FP16 addition, and raises relative displacement error by at most 0.0018 percentage points. Its benefit is a local inverse that needs no recovery stream. The alternative keeps the conventional sum. The CPU reference holds one live projection and uses scalar arithmetic on each entry. Its peak process RSS was 33,440 KiB. The side-information comparator used 33,676 KiB. These include Python and loading overhead. The executable, kernel sources, checksum lists, case identities and factor files are separate costs. No application-level memory or runtime superiority follows.

The study used the already published three-step factors and no prompts. It cannot show a new task being learned. Returning to this FP16 representation is a different guarantee from returning to an IQ03 or WH01 integer lattice.
