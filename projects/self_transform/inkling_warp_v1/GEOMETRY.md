# What the weight projection can and cannot establish

Compare fitted rank-one targets D = b aᵀ on their original matrices W.
Fit each matrix independently under squared Frobenius distance. Across
all 120 sites, report

    1 − Σ ‖D − X‖² / Σ ‖D‖²

for the generated change X. Zero is the unedited baseline. A negative
value is possible after rounding. This number is not accuracy or a
fraction of corrected answers. No prompt or generation label goes into
the projection. Prior LoRA training has already used task examples.

### Spectral curve

For W = U diag(s) Vᵀ the implemented map sends s to (1+α)s+βs³.
Compute the same matrix as (1+α)W + β WWᵀW. Regress D on the two
orthogonalized columns W and WWᵀW−cW with c = ⟨W,WWᵀW⟩/‖W‖².
Round α and β to binary16 and check the derivative lower bound using
‖W‖₂² ≤ ‖W‖₁ ‖W‖∞. This certifies monotonicity on the original
spectral interval only. It does not guarantee an exact inverse after
BF16 and FP16 conversion.

Changing only singular values cannot generally reproduce a rank-one
target. Even with unrestricted coefficients, in a fixed thin SVD the
best projection captures exactly Σᵢ (uᵢᵀb)²(vᵢᵀa)² of its energy because
the matrices uᵢvᵢᵀ are orthonormal. The cubic family is more restricted.
For example, b=u₁ and a=v₂ give zero capture at any choice of curve.
Conversely a matched singular pair admits a perfect unrestricted fit.
The experiment measured the cubic, not the unrestricted upper bound.

### Two rotations

The adjacent-column family shares one angle per matrix. Write J for the
quarter-turn of every adjacent pair. The fitted angle is
atan2(⟨D,JW⟩, ‖W‖² + ⟨D,W⟩). Separately, project.py checks a three-shear
nearest-integer rotation on a row lattice using bounded signed arithmetic.
The integer test undoes the shears and checks each original integer matrix
hash. That diagnostic is separate from the floating rotation used to generate.

The stronger rotation acts on the output plane spanned by b and Wa,
orthonormalized to u,v. The rotated portion is P W with P = uuᵀ+vvᵀ.
Set J W = (uvᵀ−vuᵀ)W, substitute P W for W in the angle formula and
rotate only the plane. Skip zero targets. This preserves the column Gram
matrix in real arithmetic. To reproduce D exactly would require
(Wᵀb)aᵀ + a(Wᵀb)ᵀ + ‖b‖²aaᵀ = 0. For a nonzero rank-one target this
requires Wᵀb = −‖b‖²a/2. A rotation can change the model without meeting
that restrictive condition. Geometry alone does not decide behavior.

### Storage and reset

Each 512-byte projection record carries 120 four-byte parameters or pairs
plus a 16-byte header and 16-byte integrity trailer. The first WG01 plane
record omits the fitted B sign and scale codes. WG02 repacks four header
bytes with the ten signed steps. The 480-byte angle payload stays unchanged.
Only WG02 is used to claim independent reconstruction of the plane. All
decoders need the exact original W and shared decoder code. Checkpoint
identity is checked against the full pinned manifest digest separately.
Recorded decode fingerprints cover the compiled BF16 tensors. Upload
fingerprints cover the FP16 buffers read back on the device.

LR01 encodes the exact fitted LoRA in 32 bytes. It uses a 4-byte format
tag, 4-byte PRNG seed, ten 3-bit codes packed in 4 bytes, 4-byte model
fingerprint and 16-byte checksum. The decoder fixes the site order,
parity sharing and 0.04 scale grid. This is specific to these two seeded
training runs. It does not compress arbitrary trained adapters to 32 bytes.

The expanded files and runtime buffers still cost memory. The projection
run stages six sets of rewritten matrices on disk. Restoring reads the
original checkpoint. Neither the plane nor the spectral replay demonstrates
a standalone inverse from a mutated BF16 checkpoint. The row-lattice
diagnostic changes the representation once before checking exact reversal.
