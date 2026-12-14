# Reproduce the three readouts

Set STUDY and MODEL according to the [recurrent comparison](../duel/REPLAY.md). Set FIRST and SECOND to the absolute directories of the completed [sign](../bithead/REPLAY.md) and [lattice](../route/REPLAY.md) runs. The scoring files alone do not suffice. The launcher reads the selected packet files and the pinned model on disk.

~~~sh
mkdir lanes-check
cd lanes-check
bash "$STUDY/inkling_warp_v11/lanes/stage.sh"
nice -n 10 timeout 5m bash start.sh
python3 -B judge_lanes.py . "$FIRST/runs" "$SECOND/runs" |cmp - verdict.json
~~~

The source manifest, the full head digest, the selected rows and all selected files must match. New elapsed times can vary. The numerical test needs NumPy, Python and a C11 compiler. In the committed directory, bash verify.sh checks the receipts and selected artifacts. Set WITH_TENSORS=1 to also run compiled unit tests and a complete generated-input stress test. Reproducing the actual model hashes needs the original shards.

## What the numerical comparison checks

The first process reads the 64 original rows directly from the shard offsets. It builds each target state from scratch using NumPy and obtains a digest for each exact coefficient array. This process ends before the live test. The live process reads every byte of the output head once. It changes the same words for both layouts. Only one implementation has write access at a time. The display of active readouts, all recovered body digests, each source and destination state and the final full head are verified. The scorer independently checks timing arithmetic, the roster, all switches, removal order, state hashes and branch identities. It does not run the language model.

At startup the runtime verifies the three program digests against the selection logs. Individual installs read one file, validate its envelope and bound symbols, confirm the source-state digest and write after all checks. The installed file can then be discarded. Removing a slot does not load or regenerate the file. Keeping the file on disk is useful if a caller later wants to reinstall. The standalone test also installs, deletes the test files and removes each in a different order on generated data.

The tagged readout must be selected by the controller at every read. BF01 uses the original BF16 magnitudes, FQ01 uses the original integer residuals plus a selected code and the binary classifier reads signs alone. The coefficients match the original scoring paths. If used for prediction one must also retain the respective output rules, including whether to apply the output cap. The program source, codebook, UI or dispatcher, availability of cold files, and the eight expected hashes do not disappear when the active bodies are embedded.
