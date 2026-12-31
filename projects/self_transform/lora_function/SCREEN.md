# Screen one decision at a time

For future [G4](../README.md#g4-specialization) bin studies, test the proposed
replacement against stock and its teacher first. A different teacher search
has its own two-arm screen. The [existing six-arm run](swift/fresh/PLAN.md)
keeps its pinned worker and reader. Never add a stop to a run in progress.

## Before launch

Use this screen only when fewer decode steps and lower serving time are necessary
for the claim. Freeze the question set, candidate, comparison, allowed net losses
for the teacher, stop rule below and independent qualification plan. Use the
existing [worker layout](state/STATE.sha256) with [screen_bins.py](screen_bins.py)
beside bins.py. Pin and check the new launcher's complete source and input
closure including the reader, requests, adapter and any edit. Keep the key off
the worker. Use a fresh directory, the existing CPU guard and an isolated timing
window. Preserve authorization and resource limits.

Example for a new 120-question screen with a predeclared three-loss tolerance
for the teacher. Choose just one invocation per decision.

```sh
python3 -Bu screen_bins.py primary requests.jsonl --window 1152 --answer 64 --max-losses 3 --swift swift-r4 --file candidate.stlr
python3 -Bu screen_bins.py primary requests.jsonl --window 1152 --answer 64 --max-losses 3 --state state-adapter --file candidate.stlr
python3 -Bu screen_bins.py teacher requests.jsonl --window 1152 --answer 64 --max-losses 3 --state state-adapter
```

The first two compare a file with its teacher, Swift rank 4 or #3. The third
tests #3 alone as a teacher.

The arms rotate per batch on one loaded model, at identical effort and prompts.
After each arm is removed, the worker compares its minimum possible steps
(already spent plus one per remaining request) with stock's maximum (spent plus
window minus prompt length minus two per remaining request). The pinned
[decoder](../wgsl/generate.py) reserves six slots and can use
four for opening and closing a thought. A tie already rules out a strict saving.
Once stock finishes, the replacement or standalone teacher must also beat its
serving time including installation and removal. No extrapolation from partial
timings, accuracy guesses or thresholds on the fraction of savings retained.

## After the screen

Exit 3 means stop. Keep the reason, skipped counts and partial hashes in
`screen.json`. There are no complete arm receipts to grade. Errors including
failed undo invalidate the run. Neither outcome can advance. Exit 0 from the
worker only seals the results. Publish the printed digest of `screen.json`
before opening the key. It binds the receipts and their answer hashes.
Check all pins against the frozen inputs. On the grading host, from this
directory, run the [reader](read_screen.py) against the published digest.

```sh
python3 -B read_screen.py primary "$PUBLISHED_DIGEST" "$KEY" draw.json
```

Every draw reuses the same question ids, so another draw's key would grade
without an error. [make.py](state/make.py) writes `draw.json`, which pairs the
requests and the key by hash. Publish it with the plan, before the run. The
reader refuses a run or a key that does not match it.

The teacher must stay within its declared loss limit. A file must match or
beat both stock and teacher on correct answers. Both must save steps with the
upper end of the paired 95% interval below zero, resampling whole sets. The
reader returns `stop` (exit 3) or `qualify` (exit 0). Only the latter warrants
further work. It grants no authority and establishes no G4 win. Keep the
required fresh blind test, matched rivals, nearby skills, full cost, exact undo
and independent review. Never reuse opened questions as unseen evidence.
