# IQ02 undo diagnostic on Jupiter

Independent mechanics experiment on the same two projections. No holdout
data. Compile both IT01 choices from 758c02566, retaining their compressed
demonstrations and step. Add 27 bytes for 12 competitor IDs and four bytes
for interior offsets. These decisions depend on the downstream network.
Recomputing them on edited weights would make rollback circular. Regenerate
target IDs from the packet text and keys from the model at each step.
Include the model fingerprint and checksum, validate the full runtime pin.

Start from the loaded FP16 GPU projections. Form one mutable signed int16
array per projection with FP32 row scales max(abs(row))/16384. Record native
and lattice hashes separately. The GPU consumes a derived FP16 view each
time. Quantization is lossy. On the first two archived task prompts per
sample, require the same decoded answers before and after conversion to
claim local output parity. A difference blocks an equivalence claim but
is still informative about whether inversion on the lattice works.

For each projection, regenerate the selected twelve terms, normalize to
0.25/sqrt(2) Frobenius length and round per entry in row units with JS
Math.round. Reject every nonfinite or out-of-int16 result before writing.
Apply at 23 then 22. Undo at 22 then 23 so that the restored prefix
regenerates each key. No saved directions, original matrices or delta
arrays may serve as the undo source. At each edit record the direction,
scale, integer and GPU digests. Require standalone A and B, clear AB and
reapply B to remove A, compare against B standalone, then fully clear.
Require every round trip to recover the lattice, scales and derived GPU
bytes exactly and replay all four answers from a fresh state at the end.
This checks ordered restoration and replay. It does not establish that
direct subtraction in arbitrary order works.

Count the host lattice in addition to device weights. Report separate
temporary buffers and process peak memory. Include support replay, transfer
and hashing in switch times. Four generation probes are engineering checks.
All previous performance claims and gates remain unchanged.
