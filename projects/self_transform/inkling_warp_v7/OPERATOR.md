# DL08 paired projection edits

Doppler's Inkling loop feeds the sigmoid-gated attention output into
self_attn.o_proj.linear.weight. For 24 heads of width 128, the key
coordinate is 128 times the head index plus the lane index. A program
selects 32 disjoint adjacent lane pairs in layer 23. The 2304 rows
therefore contain 147456 addressed weights. The GPU binds a single
u32 per pair and gives that address to one invocation. No MoE weights
change. Layer 17 occurs only in the offline tiny-fixture check.

## Numeric representation

Map a positive binary16 number to the number of positive steps from
+0 on the finite ordered grid. Negative numbers occupy ranks from
-31744 to -1 with -0 immediately below +0. Rank is a bijection that
preserves signed zero. Reject NaN, infinities, and any path leaving
the finite interval. No clipping or wrapping. Round integer ratios
to nearest with ties away from zero.

For paired ranks x and y, replace x by x + F(y), then y by y + G(x).
Subtract G from y first, then F from x. The frozen readout sign
per row multiplies both step strengths. It comes from the difference
of the YES and NO output weights, with positive sign for a tie.
This is an alignment hypothesis, not a measured gradient.
The precomputed sine table contains 256 signed integers with unit
4096. It is shared decoder state. F uses sine and G uses one minus
cosine with period 16384 rank steps. Linear uses proportional
increments, rotation adds a third shear, and translation is constant.
Rotation is a rounded lift on rank coordinates. Neither this rotation
nor the linear lift is linear on decoded FP16 values.

The native runner chooses adjacent pairs by fitting examples only.
A CPU copy at setup measures actual FP16 movement and computes the
expected installed hash. It is cleared before device writes. The
inverse never receives original weights. Two GPU dispatches check all
intermediates before committing a change. Before and after hashes
read back the whole 14,155,776-byte matrix for verification. These
readbacks are separately cleared. This version measures a switch with
full verification. It cannot establish an advantage over fusing edits
into matmul. No peak memory claim follows from the byte ledger.

## Representation cost

DL08 uses a 32-byte header including a 16-byte model pin, layer,
site, curve, count, reserved seed and short LUT tag. Thirty-two 8-byte
records specify packed column indices and signed strengths. The
checksum is 16 bytes. Each 304-byte packet must count separately.
The code in curve.mjs and lift.wgsl is shared. The LUT occupies 512
bytes on disk and 1024 bytes as an int32 buffer. The device also
uses 9,216 bytes of row signs, 268 bytes of dispatch parameters and
a four-byte error flag. The model and Doppler runtime are prerequisites.
Support vectors, CPU calibration, diagnostic buffers, GPU staging and
per-query work are outside the packet. There is no standby weight
backup for restoration.

The three shared sources curve.mjs, lift.wgsl and gpu.mjs total 5,149
bytes on disk. This excludes the harness, fit procedure and native
runtime. The time table charges CPU movement calibration and full
digest verification separately from the support inference. The
matrix readback alone exceeds the size of all three sources.
