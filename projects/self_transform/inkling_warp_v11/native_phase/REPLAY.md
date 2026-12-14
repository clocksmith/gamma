# Replay the native merge

From this directory **bash verify.sh** checks the manifests, decompresses the row certificates and recomputes every comparison using the Python standard library. A separate polynomial evaluation in [grade.py](grade.py) packs coefficients into nonoverlapping bit fields of a single integer. It checks the cumulative count at the reported optimum and at one fewer exchange. A coefficient to degree t is bounded by 3072 raised to 2t, since at most 2t of 3,072 positions change. No reciprocal approximation or floating logarithm enters this check. A compressed row certificate lists counts of feasible sources and bin sizes, with no column locations or actual index to restore. It is not itself a backup.

**WITH_TENSORS=1 bash verify.sh** also requires a C11 compiler with _Float16, NumPy and PyTorch. The tests compare both signed zeros and the entire promoted alphabet under ten shifts, all assignments on small bins, large integer ranks, signed-zero aliases, last-row failure and a numerical replay of all six methods. The standalone audit cannot establish that the files were evaluated on the declared weights. A full repeat must read those arrays.

Use the provisioned model and data access from [the adapter replay](../peft_live/REPLAY.md), including the model manifest and pinned public numerical files. No repository code is downloaded with the factors. The four learned controls are already committed under [duel/runs](../duel/runs/). To repeat in Bash, export MODEL pointing to the original shards and OUT pointing to a new private output path. From this directory run

    source setup.sh
    bash lock.sh |cmp - LOCK.sha256
    nice -n 10 python3 -B -u run_native.py --public-factors --out "$OUT"
    python3 -B grade.py "$OUT" > "$OUT/grade.json"

Alternatively pass --pipe to run_native.py with the stdout of **python3 -B ../radius/matrix.py LAYER --pipe** for 17 then 23. The recorded run read those two arrays remotely. The original BF16 and starting FP16 pins both have to match. The conversion discards the original input and preserves only its digest and the active FP16 grid. The 64-row double product uses the same rank order and original scale in all arms. The published factors use gain 1 or 2, representable exactly in the working format. Ordinary exponential ranges and promotion gaps matter. A different model need not have the same capacity.

The audit computes independent binary16 sums and compares both endpoints and both outside neighbors of every proposed interval. It recomputes the sorted word list of each ordinary and encoded row and checks every upper 15 bits. The mutation process has a full read-only preflight followed by a write, under one exclusive writer. Preflight checks both active state and factors. On inverse the only data beyond active words and factors needed to reconstruct values are the method, shape and shared decoder. The external method additionally needs the rank stream. Initial, deployed and factor digests check integrity. No recovery from a process crash during commit is provided.

Compare the saved and new per-site hashes and counts. Timings, process high-water RSS and archive compression bytes can be machine dependent. The verifier commits to the decompressed numerical certificates. Raw factor weights and the external recovery indexes from the public runs are absent from the repository.
