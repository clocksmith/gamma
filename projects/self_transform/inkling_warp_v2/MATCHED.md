# Local derivative diagnostic, separate from the GPU decision

Keep the v1 CPU reference, four strict training rows, tail site, FP32
arithmetic and target loss. Compare the original unit direction with
64 independent Gaussian key matrices (seeds 1789368711 through 1789368774)
using the SAME twelve output contrasts and normalization. Per direction
use one forward derivative to choose the sign, then five support evaluations
at 1/64, 1/16, 1/4, 1, 4 with no-op eligible. Freeze that step before
computing the query derivative or loss. Score the first four primary
strict evaluation rows in archive order. They are excluded from fitting
but already public development data. Reuse the exact same cached inputs.
Report the anchored rank, signed and absolute slopes and selected query NLL
against all 64 draws. One dataset and one direction family. Seeds do not
replicate tasks. No claim about open generation from this diagnostic.
Allow CPU work during GPU inference if memory guards hold. No speed claims.

The initial c5ceb2d6a diagnostic halted on its unit-length assertion before
the first random direction completed. A 2304 by 3072 FP32 Gaussian tensor
normalised with PyTorch's FP32 norm measured 1.00002432 by the same norm
and 1.00020257 in FP64. Use FP64 accumulation for the Frobenius norm and
the unchanged 1e-5 check for every arm, keeping FP32 directions and tail.
Restart from scratch. The partial CPU record in interrupted is excluded.
No change to seeds, data, search, the GPU comparison or any threshold.
