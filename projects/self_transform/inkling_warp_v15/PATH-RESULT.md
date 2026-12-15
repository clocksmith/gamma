# The coding gains survived the original expert decisions

The attention edit changed **which eight experts ran at 52,170 of 81,744 positions**. Forcing the original expert choices and their original mixture weights still preserved exactly the same 15 of 16 correct functions. Both forced variants lost one of the 15 previously correct factual answers.

The large number of differences could suggest that changes in expert selection carry the new behavior. The [same-prefix intervention](MEDIATION.md), fixed in 295e6a93a, shows those changes were **unnecessary for these 15 successes under this intervention**. The experts still ran on edited inputs. Nothing here shows that experts themselves are dispensable, or that a model trained without router updates would have found this solution.

## What remained the same

- The unmerged Q/K/V-only path reproduced every text of the installed attention-only specialist on the 16 development requests. All 15 factual successes survived.
- With the original expert IDs in their original order and weights recomputed on the changed state, the entire predictions file had the same SHA-256 as the natural run. This includes the failure on `star`, where all three versions passed 22 of 324 argument pairs.
- With both original IDs and original mixture weights, `cotton` used 38 generated tokens instead of 33. Both implementations passed all 324 pairs. The remaining 15 texts were identical to the natural run.
- Both interventions lost `keep-15`. After each arm the original factual logits and whole-model digest returned exactly. Preservation while active and restoration after removal are separate properties.

## Why this comparison is informative

The unedited control read the same token prefix as the changed computation at every step, including after the latter produced a different token. Each side maintained an independent cache. The uninstrumented reference matched the natural prefill. The control prefill matched the two archived base batches. Both paths used one resident checkpoint. As a diagnostic the pair requires two forward computations per position and up to 1,231,555,744 cache bytes. It would make a poor serving shortcut.

The [recount](PATH-TABLE.md) separates changes to the list, changes to the set and how many individual members were replaced. The natural path changed membership at 63.82% of positions while replacing only 12.78% of all eight selections. By depth, membership changes rose from 20.41% in the first six visits to 84.03% in the last six. That breakdown is descriptive. Repeated observations in a trajectory are dependent.

Four demonstrations already solved all 16 functions. This development result changes the causal interpretation, leaves the reserve closed and earns no advantage over a competitor.

## Replay

The public files contain [counts and digests](receipts/mediate01.jsonl) and the [natural](receipts/mediate01_natural.score.json), [IDs](receipts/mediate01_ids.score.json) and [both](receipts/mediate01_both.score.json) scorecards. The standard-library recount checks the grader's pinned input hashes, per-case outcomes, every paired batch size and restoration.

~~~sh
shasum -a 256 -c --quiet PATH-RESULT.sha256 MEDIATION.sha256 GRADE.sha256 CPU.sha256 MASK.sha256
python3 -B paths_report.py | cmp - PATH-TABLE.md
~~~

For a new measurement use the [pinned CPU setup and separate grader](HEMLOCK.md). Retain `receipts/cpu01.jsonl` on the worker as the original prefill reference. After sourcing the CPU environment, run `nice -n 10 "$PYTHON_BIN" -Bu mediation.py NEW_EMPTY_DIRECTORY` and capture standard output. Score the three private prediction files on the grading host with the original dev keys. No further fitting or evaluation inputs are needed.
