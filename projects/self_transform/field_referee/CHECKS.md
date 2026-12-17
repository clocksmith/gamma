# How to recheck the field decisions

The decision is whether even a perfect referee on a fixed list of requests could have recovered four complete calls beyond the stronger original control. The [primary plan](PLAN.md) and the [simple example control](HISTORY.md) are unchanged.

## Public replay

Once the observations are available, use Python 3.11 or later. From this directory the short check runs with the standard library alone. It reconstructs referrals from the signal values using pairwise fractional ranks, recomputes the bounds from the individual outcomes and compares the two digests. It also checks the four action rules using their recorded proposals.

```sh
python3 -I -S -B independent.py observations.json
python3 -I -S -B diagnose.py observations.json
```

Each observation records a hashed case identifier, the action match, first raw error class, summary timings, readout signals and one score for each possible span at each decision. The first decision has 38 names. The second includes index 38 for ending the call. A null score is an unavailable choice. Each list under direct and corrected gives the indices of branches that produced an entirely correct answer. An empty list means that even the ideal choice failed. No user text, target text, answer tokens or model files are needed for the recount. Recomputing these totals does not reproduce the original inference or independently validate the linguistic judgments.

## Additional checks for the grading machine

These commands also require tokenizers, Node 22 and the paths from [BUILD](BUILD.md). Use a fresh private directory for each run. For a single complete run, set RUN to the result directory inside the development transfer and PRACTICE to the corresponding practice result. Keep the adjacent guard logs and exit codes. Set PAYLOAD and TOY to the development and practice inputs.json files. If there is more than one disjoint completed range, use the ordered list of result directories in place of RUN below and concatenate their event logs in that order as EVENTS.

```sh
shasum -a 256 -c FREEZE.sha256
shasum -a 256 -c EXTRA.sha256
shasum -a 256 -c CHECKS.sha256
python3 -B -m unittest test_score test_second test_gates test_history test_replay test_diagnose
python3 -B test_audit.py "$PRACTICE" "$TOY" practice.sha256
python3 -B check_language.py "$PWD" "$PAYLOAD" "$DESKS" "$TOKENIZER"
python3 -B audit.py "$RUN" "$PAYLOAD" dev.sha256
python3 -B gates.py "$EVENTS" "$NEW/picks.json"
python3 -B history.py "$DESKS" "$TOKENIZER" "$EVENTS" "$NEW/history.json"
python3 -B pregrade.py "$ARGUMENTS" "$TOKENIZER" "$DESKS" "$EVENTS" "$PAYLOAD" dev.sha256 "$NEW/picks.json" "$NEW/history.json" "$RUN"
```

Only after the two fork panels and both sets of proposals pass checks, grade the open development export and derive the public observations. The last step labels each raw failure by the first disagreement in action, field presence, name or value. This breakdown is descriptive and cannot alter the gate.

```sh
python3 -B score.py "$ARGUMENTS" "$TOKENIZER" "$DESKS" "$EVENTS" "$NEW/first.json"
python3 -B second.py "$ARGUMENTS" "$TOKENIZER" "$DESKS" "$EVENTS" "$NEW/next.json"
python3 -B gates.py "$EVENTS" "$NEW/picks.json" "$NEW/first.json" "$NEW/next.json" "$NEW/ceilings.json"
python3 -B publish.py "$NEW" "$PAYLOAD" dev.sha256 "$ARGUMENTS" "$TOKENIZER" "$NEW/observations.json" "$RUN"
python3 -B replay.py "$NEW/observations.json"
python3 -I -S -B independent.py "$NEW/observations.json"
```

A wrong action persists across all interventions. For unchanged literal spelling, an incorrect value after the correct name also cannot be fixed at this or any later field. The branch forcing the same name reproduces the original, and a different name would itself be wrong. This argument applies to the direct call. A subsequent deterministic repair can change which spelling succeeds.

Signal ranks use the whole batch. Hardware counters include exploratory state capture and replay. They cannot establish online accuracy, latency, adaptation or a blind result.

The research worker used Node 22.22.1, webgpu 0.4.0 and blake3-wasm 2.1.5. The [dependency digests](runtime.sha256) refer to the physical worker and its existing environment. Host checks here used Python 3.14.2, tokenizers 0.22.2 and Node 22.20.0. The live service was not replaced.
