# Reproduce the project trials

Start at the directory containing [the frozen comparisons](PLAN.md). These are development controls on fictional requests. No project descriptions, decision keys for the later requests or scoring code belong in a worker. Each method gets the same examples. The worker makes a suggestion before the user supplies either correction.

## Before the first response

Build the [interactive worker](../inkling_warp_v16/owner/BUILD.md) and [revision worker](../inkling_warp_v16/book/PLAN.md) in private directories `$OWNER` and `$BOOK`. Use the tokenizer with SHA-256 in [the input builder](runner/inputs.py). Set `$OUT` to a fresh private directory. Check the five unrelated rehearsals. Each generated bundle verifies the entire source closure of the interactive worker, uses the revision worker's service guard and replaces only the study entry and paired request program.

```sh
shasum -a 256 -c BUILD.sha256
for mode in alone together set plain retrieve
do
    python3 -B runner/build.py "$OWNER" "$BOOK" "$TOKENIZER" "$mode" "$OUT/$mode"
    cmp "$OUT/$mode/transfer.sha256" "practice/$mode.sha256"
done
node runner/test.mjs "$OUT/alone" "$OUT/together" "$OUT/set" "$OUT/plain" "$OUT/retrieve"
```

The rehearsal uses two toy jobs, two confirmations and one later question each, plus unchanged repeats. The CPU test uses the actual scheduler, simulated histories and simulated logits. It checks the exact history on every restore, the approved examples in each file, complete cleanup and equality to solo use after each removal. For the development stream supply the authorized `queue.json` as the last build argument. Use a different directory and pin the new five manifests before inference. The SHA-256 of the canonical item order, including final newline, is `eeeb18882b145de1bfbc02ad5304ec51c0c84a3ac8aab7ca5805ebd38d40fd75`.

## Device procedure

Retain the same private service and memory checks as the [resident trial](../inkling_warp_v16/resident/BUILD.md). Check transfer and source hashes after extraction. Require an exclusive GPU lease, one worker per device, original service health and enough capacity for the full expert layout. Run the guarded resident trial with sequence 0 for the rehearsal and 2 for the development stream. The mode must match the input and the compiled entry point. Do not run concurrently with service changes. Save health, return status, events and monitor logs. Include every exported lesson and the observation stream in the SHA-256 inventory. A failure stops dependent runs until diagnosed.

The evaluation script expects `RUN INPUTS PIN OUTPUT` with an existing recording directory, its matching input and transfer manifest, and a new output filename. Use `--private` to examine every observation and lesson where stored. Use `--alone FILE` for the paired and retrieval arms, pointing at the verified solo archive. Work sequentially. Rerun the checks on the restored public recording without `--private` and compare the output exactly. The verifier recomputes the approved lesson bytes, command order, token and dispatch counts, allowed choices, history links, repeat signatures, surviving project after removal and both conversation probes. No answer key enters this check.

Report decisions before and after feedback separately from replays. Budget 60 seconds of additional confirmation work per family over its 16 teaching items and show actual service costs including the ordinary answers. A failure to fit a device or time ceiling must remain visible. These methods keep the checkpoint frozen. A cheaper joint read cannot establish a quality win without the [other comparisons](PLAN.md).
