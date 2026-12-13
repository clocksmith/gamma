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
