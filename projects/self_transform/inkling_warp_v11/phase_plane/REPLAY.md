# Reproducing the plane test

Run **bash verify.sh** here with standard Python and shasum for the locks, checksums, recalculation of every comparison from per-site integers and regeneration of [the tables](TABLES.md). Run **WITH_TENSORS=1 bash verify.sh** with NumPy, PyTorch and a C11 compiler for the two implementations on synthetic grids. This includes different starting states with the same metadata, tied residues, an error on the last of 2,304 rows, all-or-none preflight and a noncommuting stack. The small tests and receipts alone cannot establish a recomputation on the checkpoint.

For the full measurement use the checkpoint and environment from [the public adapter run](../peft_live/REPLAY.md). Set MODEL to the private model path and OUT to a new private output directory. These are Bash commands from this directory. The pinned factor downloads are numerical arrays only. There is no model generation or imported publisher code.

    source setup.sh
    bash lock.sh | cmp - LOCK.sha256
    python3 -B test_plane.py
    nice -n 10 python3 -u -B run_plane.py --public-factors --out "$OUT"
    python3 -B pp_judge.py "$OUT" > "$OUT/grade.json"

If the checkpoint is remote, supply --pipe to run_plane.py and stream the output of **python3 -B ../radius/matrix.py LAYER --pipe** in the order 4, 6, 7, 8, 9, 10, 13, 14, 16, 18, 19, 20, 22 with binary stdout. The probe checks the original BF16 hashes, the rounded codes and scales, each pair of factors, every full reference merge and the ordinary BC01 deployment. Different arithmetic libraries may change a fit. Report any failure to reproduce [the previous field](../radius/README.md). No parameters from a fit on different platform arithmetic are accepted as the same packet.

The grader uses exact rational arithmetic for the threshold tests. Compare the grade after removing median_ms, which is machine and load dependent. The process records wall time and RSS separately. The measurement runs on one local CPU thread. The older paired turn is credited with its best known lower bound or exact finite optimum. This gives the earlier method an advantage in the comparison.

The read-only NumPy scorer consumes the same decoded directions as the C mutation kernel. It uses signed floor and stable sorting for the middle step. The C code uses truncating division and repeated maximum selection. Compare the intended and actual SHA-256 of the entire live array including scales. Only the writer changes the array, in two passes, on a single thread. No target displacement, preflight candidate or original weight matrix survives as an input for reversal. A full-direction reference still requires the two original LoRA factors. The shared address list and approximate means are charged in full. The hashes are integrity checks, not protection from an untrusted program. Correctness assumes an uninterrupted, exclusive writer.

The frozen declaration uses distances in the original weight units. In particular “within 10%” means a norm ratio strictly below 1.10, or a squared error ratio strictly below 1.21. The row-length test compares exact interval bounds as specified in [the derivation](MATH.md). An accepted stack first runs A, B, the inverse of B, the inverse of A, B and the inverse of B. The third through fifth transitions remove A. The last undoes B. Also reverse the roles. They can lead to different intermediate arrays while still returning to the same starting bytes.
