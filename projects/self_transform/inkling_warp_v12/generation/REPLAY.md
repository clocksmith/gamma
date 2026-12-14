# Reproduce the generation screen

Run `bash verify.sh` to check the receipt, the coefficient example, the independent interpreter over saved expression trees, factual decisions, training order, three-site installs and whole-checkpoint return. Set `WITH_TENSORS=1` to exercise every small packet decoder. Only a model rerun can check the withheld token traces and initial parsing. Generations are inert data. Do not execute generated functions.

For the local weight example, use the model directory in [the CPU replay instructions](../service/REPLAY.md). All three ordinary matrices start as the exact FP32 expansion of the BF16 source. The edit never rounds an initial weight to reach the grid. It skips a pair if either coordinate is outside the registered domain. The trace is for this pinned checkpoint.

~~~sh
export PYTHONPATH=../response:../siblings:../lifts
tmp=$(mktemp -d)
export LIFT="$tmp/libgqa12.so"
cc -std=c11 -O3 -fPIC -shared -I../lifts ../siblings/gqa_pair.c -o "$LIFT"
python3 -B ../response/handoff.py --send "$MODEL" |python3 -B pair_trace.py --live
~~~

To repeat the complete training and scoring run, first reproduce the [full teacher screen](../languages/REPLAY.md) in a private scratch directory and leave the data and measured results there. Do not supply a reserved assessment set. Keep STUDY, MODEL and the local provisioned file paths from that screen. Then, in the same scratch directory, run the following with six CPU threads as specified in start.sh.

~~~sh
d="$STUDY/inkling_warp_v12"
bash "$d/generation/stage.sh"
bash generation/start.sh --functions
python3 -B "$d/generation/audit_functions.py" functions-run . >audit.json
~~~

Compare initialization, training membership, packet bytes, generated token digests, gates and both restoration checks first. Hardware, thread placement and numerical library changes may alter outputs. Compare clocks only within a matched run. Run the optional offline spectral calculation as in [siblings](../siblings/README.md) with one copy of each of the seven GS12 files renamed from .bin to .gs12 in a temporary folder supplied as the argument to rank_gqa.py. This offline computation has access to the original arrays and a separate writable set. It is excluded from the operational rollback, memory and timing measurements.

Two launches failed before the recorded fit. [The first excerpts](first-attempts.txt) show a C shared library that shadowed a Python module and a mismatch between the two wrappers used to digest the same logit bytes. The first repair renamed the library to libgqa12.so. The second retained both the raw digest and the original digest of the list of block digests so that the comparison actually tests the same quantity. Neither attempt reached an optimizer step or generated a development answer. The successful launch used the same supports and thresholds. The logger records wall time from loading the model through closing verification. The separate scorer runs after the model process exits.
