# Inkling weight functions on a reused expert block

This is a development intervention. No blind comparison or policy fitting.
Use only train row 0 of each Reploid task to count routes, and validation
rows 0–1 of each for generated comparisons. Both tasks concern byte ranges.
They share a skill. Do not use these four examples to infer transfer.

Count the routing decisions at physical layer 12 on each pass and each
token including decode. Use the two most frequent experts pooled over the
two train prompts, breaking ties by lower id. Materialize their FP32 down
projections from packed NVFP4 with the original scales. On the same two
matrices compare original packed execution, FP32 identity, gain, bend,
constant rotation and radius-dependent twist. Write the new matrix products
over the selected expert outputs before reducing routes. Leave the packed
weights intact. Count the extra buffers and retain the original dispatch
for all routes. This implementation tests effects, not optimized throughput.

Fix s to the pooled RMS of the two matrices. Bend each weight x to
s sinh(1.075 asinh(x/s)). Twist adjacent input-channel pairs in each output
row through 0.15 tanh((x²+y²)/(4s²)) radians. Derive the gain above one and
the positive constant angle by matching Frobenius displacement to within
one millionth of base norm. Apply on all three visits. Also apply the exact
same twist weights only on visit one or only on visit three. Count complete
correct JSON strings and broken answers against identity. Compare packed
and FP32 identity separately. Require identical greedy text and route counts
after switching off on a new request. Keep any failures visible.

Separately measure FP32 inverse errors and the exact integer three-shear
map on a new lattice at global max/16384. A nonlinear alternative conditions
each shear angle on its unchanged input. It is not the radial twist. Report
its displacement mismatch. Require signed bounds, exact intermediate and
final hashes without clipping or wraparound. Never credit discarding FP32
scratch as an inverse. No adaptation campaign, paid services or downloads.
