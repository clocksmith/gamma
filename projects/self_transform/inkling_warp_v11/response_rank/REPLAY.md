# Checking the calculation

The minimum-rank test has three independently inspectable layers.

1. [Source and deployment](../phase_response/REPLAY.md). The public factors must be those confirmed before the response comparison. All ten re-fitted packet digests at the four additional sites must match. For the selected and strongest comparator packets the integer deployment hashes must agree with both application passes in the response study. No second selection. The materialization check regenerates the integer differences by tile without writing the live model.
2. [Exact energies](summary_exact.py). Given the source inputs, scale public factors and the activations by powers of two and calculate the three small integer Gram matrices. Each of the 36 records keeps both squared norms, budgets for the two selected methods and bounds on possible rounding movement. Its bits field specifies the negative exponent of the pair of measurements (weight first). The left and corresponding right Grams have been scaled together so tr(GW) and tr(GR) already give the two numerators. The physical amounts are these integers divided by the corresponding powers of two. These aggregate records contain no per-prompt activations.
3. [Rank inequalities](proof_int.py). No model, PyTorch, adapter or Internet connection is required at this stage. Run bash verify.sh with Python, NumPy and shasum. It tests exact arithmetic, rechecks the connection to the published aggregate errors, generates numerical bases afresh and verifies every reported interval using integer operations. A different floating-point library can suggest different bases. A looser certified bound fails the replay.

For a full repeat, use the same scratch inputs as the response experiment. First complete and verify that study. Remain inside its directory. With the pinned model on the same host, set MODEL, CACHE (the private activation directory) and DEST (an empty directory) as absolute paths. The current directory contains the matching measured/ and checks/ results.

    export PYTHONPATH=.:../phase_response:../response_rank:../complex_budget:../complex_turn:../complex_lora:../peft_live:../peft_check:../duel
    export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
    (cd ../response_rank && shasum -a 256 -c LOCK.sha256)
    shasum -a 256 -c FIT.sha256
    nice -n 10 python3 -B -u ../response_rank/measure_exact.py --public-factors --cache "$CACHE" --out "$DEST/measured"
    python3 -B ../response_rank/replay_rank.py "$DEST/measured" . > "$DEST/verdict.json"

As in the [response replay](../phase_response/REPLAY.md), adding --pipe with the same seven verified arrays on standard input permits a separate checkpoint host. This was the mode used here. No activation or model bytes are written into this repository.
