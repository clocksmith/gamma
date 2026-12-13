# Reproducing the IQ03 replay

Run `bash verify.sh` in this folder with Python 3, Node 22 and the sibling
Inkling warp v1 and v2 directories. This reads the committed answers offline.
The offline audit checks each recorded transition and recomputes the gate.
It cannot remeasure hardware or independently generate a device hash.

The versioned `build.py` derives qualify.mjs and supports.json from pinned
v2 session code and v1 support data. Rebuild in a disposable checkout and
compare the result to RUN.sha256. Diagnostic and prompt files are unchanged
copies of diagnostic.json and fresh/prompts.jsonl from v2. The lattice file
is copied from v2 for its row initializer. Updates run in edit.wgsl.
The gate and runtime manifest were frozen at
`60db90e020f91ac30e02c185090abf5110206629`.

For hardware use a separate empty working directory and the private
instrumented runtime in [v2](../inkling_warp_v2/REPLAY.md) with the v1
instrument.py and trajectory.py taps. Use the existing local model only.
The existing chat configuration, loader and two hooks must match the last
four manifest hashes. Do not alter the shared provider. Reserve an idle
device. Set MODEL and WATCH_GPU_PID as in v2. Copy RUN.sha256, its ten
local inputs, smoke.mjs and schedule-test.mjs to the scratch runtime.
Leave result paths absent for an initial run.

```sh
sha256sum -c RUN.sha256
node schedule-test.mjs > schedule.json
bash launch.sh smoke smoke.json
bash launch.sh qualify result.jsonl
```

The separate CPU schedule test uses Doppler's execution-schedule.schema.js
with SHA-256 c5bfb2d5d36a0ec8d94a267023f0c9c85fc49730d44ea4bdf93d1e2f4a6e05ea.
The GPU runner taps only sites 22 and 23. It never runs the layer 17 arm.
After live-provider interruption or timeout, preserve and hash the partial
stream. Verify the same manifest and idle state, then repeat the final
command against that stream. The JS program skips completed answers and
reconstructs unfinished packet states from the clean model. Its launch line
uses static defaults. The append-only stream records actual opens, repeated
setup and reconstruction. Only uninterrupted full switch sequences contribute
to the switch comparison. Never overwrite an archived result.

After a complete run, place the new log in an isolated copy beside the
scoring code. Run `python3 -B audit.py` to stdout. Timing, peak RSS and
timestamps are observational. Packet reconstruction depends on stable model
bytes, tokenizer, kernels, ordering and rounding. The packets contain
recoverable demonstration text.

## Original comparator

With full Git history, `bash verify-reference.sh` checks the specific files
used here against 9d3f243c9 and runs that version's entire offline verifier
in an isolated directory. Later terminology edits bd3c05afb and 71deed4ae
changed the v2 README, so running v2's original receipt against the newer
working tree reports a README checksum mismatch. The historical manifest
is preserved. The prompts, scorer, predictions and model receipts match.
