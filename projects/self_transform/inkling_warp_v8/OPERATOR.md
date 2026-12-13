# CL01 operator

A code is a signed integer from -32768 to 32767 on a row scale
max(abs(weight))/16384. The zero-row fallback scale is 1/16384.
A matrix is 2,304 rows by 3,072 columns. The GPU replaces a single
14,155,776-byte materialization in place. The private last projection
kernel computes dot products from the codes and scales directly.
No second projection is needed for decoding. The transformation
cannot recover information discarded during initial quantization.

Each id addresses a disjoint pair of adjacent columns. For row gain
u/4096 and per-pair half-angle tangent A/16384, set a=round(Au/4096).
Compute the sine coefficient b by rounding
2a/(1+(a/16384)^2), **after** row scaling. In exact real arithmetic
the three shears with coefficients -a/16384, b/16384, -a/16384
give the rotation with angle 2 atan(a/16384) before rounding b.
The implementation uses fixed point. Its inverse subtracts the same
rounded increments, in reverse order. It need not preserve radii
exactly. The cubic correction in beta uses unsigned arithmetic.
For abs(a) <= 1024 it stays below 2^32 including the rounding term.

After rotating, the separate wave amplitude multiplies a signed
256-bin sine table indexed by x modulo 16,384. This is a discrete
bounded nonlinear shear, not a continuous trigonometric function on
IEEE-754 bit patterns. Finally add the two translation increments.
Each intermediate must fit. The permitted maps are injections on the
accepted starting states. The current two-dispatch path preflights
the entire set and checks the error flag before committing. Both
dispatches are in one ordered command buffer in a private process.
No rollback from worker failure or concurrent writers is claimed.

The 48-byte header contains a versioned magic, layer, family, count,
layout, checkpoint and row digest prefixes and a table fingerprint.
Each of 44 records is five little-endian signed 16-bit fields for
pair index, two translations, half-angle tangent and wave amplitude.
A 12-byte checksum seals the first 488 bytes. A valid checksum does
not waive bounds, uniqueness, mode or binding checks. The packet
contains no dense basis. Row amplitudes are shared because the
readout labels never change. Another label set would require a
different row binding and measured regeneration or separate storage.
