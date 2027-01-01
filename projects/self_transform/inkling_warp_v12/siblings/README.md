# What fits in 4092 bytes at three attention outputs?

A program combining the angle, two harmonic lifts and translation changed **14,138,426** weights in the actual Inkling projections at layers 11, 17 and 23. Its displacement has **exact rank 2048 in each matrix**. That is the maximum possible for this particular choice of columns. Even the best rank-four approximation kept just 11.1–13.0% of its squared energy. All 100 switches on one Mac CPU thread matched separate direct installations and the closing site SHA-256 equaled the initial hash. The [timing requirement](TABLES.doc.jsonl) failed on every switch. These are fixed random coefficients and original model matrices with no inference. No evidence here favors pairing siblings over crossing between groups.

## Calculation

Each attention output mixes 24 heads. Every three heads share their key and value source. The first pairing combines channels with the same within-head index on the first and second heads of each triplet. The matched control crosses between triplets and changes which second head it uses. Both leave every third head untouched. Each independent four-coordinate set is closed under both pairings. A switch first computes the canonical inverse of the old suffix, then the new suffix, and does a second sweep only if each intermediate value fits. The full sequence remains local to each set. The [implementation](gqa_pair.c) uses the same exact shears and harmonic table as [CL12](../lifts/README.md).

The 4092-byte packet includes three layer records, model and version tags and a SHA-256 trailer. Per layer, 2304 sign bits and 96 magnitude bytes give a length-2304 row vector. Each group uses 24 bands of five signed bytes. Broad sharing is a real restriction. The [equal-size controls](CONTROLS.doc.jsonl) encode full two-bit rank-one factors or 672 trained coefficients for each side of a seeded rank-one map. All three packet types have a different materialized size. A 4092-byte result would be outside the original 512-byte objective.

For exact rank, write the displacement in units of 2⁻²³. Unselected columns vanish. A nonsingular 2048-column minor over the field of two elements has an odd integer determinant and hence remains nonsingular over the reals. Independent eliminations on the original binary matrix and its transpose agree. The unmodified parity calculation certifies the full bound on layers 17 and 23. At layer 11 it yields 2042.

The [additional check](EVEN.doc.jsonl) found six columns where only a translation by 24 times the signed magnitude can act. The eligibility mask excludes a few different rows from each. These six vectors have rational rank six, although they all vanish modulo two. Dividing them by eight, or first subtracting the most populated column and removing each resulting column's common integer divisor, preserves rational rank. The normalized matrices [have full parity rank](even.json). Thus some of the exact rank comes from eligibility at the edge of the numerical domain. The [spectra](TABLES.doc.jsonl) show why a certificate and an approximate representation answer different questions. The same analysis on the matched between-group control gave the same exact bound and similar spectra. High rank alone makes no prediction about which edits will aid a task.

## Reproduce

Run **bash verify.sh** to verify the archived counts, hashes and tables and **WITH_TENSORS=1 bash verify.sh** for independent numerical tests. Rebuilding the exact rank witnesses requires access to the [pinned model](../response/DOMAIN.doc.jsonl). No checkpoint bytes are distributed. The 100 changes used one resident instance of the three matrices, followed by an independent offline re-read for spectral analysis. Only that separate analysis may hold a complete copy. The timer includes direct packet decoding, flat input and output hashes and both preflight and commit. It excludes target registration and tensor reference generation. The [schedule](REAL.doc.jsonl) discloses an initial count check that failed before timing.

~~~sh
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 MKL_NUM_THREADS=1
v11=../../inkling_warp_v11
export PYTHONPATH=../lifts:../learn:../response:$v11/peft_live:$v11/peft_check:$v11/duel
scratch=$(mktemp -d)
export LIFT="$scratch/gqa.so"
cc -std=c11 -O3 -fPIC -shared -I../lifts gqa_pair.c -o "$LIFT"
python3 -B ../response/handoff.py --send "$MODEL" | python3 -B real_sites.py --check-weight-sites > "$scratch/sites.json"
python3 -B ../response/handoff.py --send "$MODEL" | python3 -B rank_gqa.py "$scratch/sites.json" > "$scratch/rank.json"
python3 -B ../response/handoff.py --send "$MODEL" | python3 -B even.py --after-parity > "$scratch/even.json"
~~~

Check the ten state hashes and 100 destinations, every pivot count and both scaled ranks. Use tolerance on the floating-point spectra. The clocks describe one threaded execution on this host. The archived pressure and timing of a single reference process cannot establish deployment speed.
