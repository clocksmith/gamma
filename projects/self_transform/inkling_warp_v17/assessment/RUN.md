# Collect decisions separately from the grading key

**The same independent grader counts a success only when both project decisions are correct.** The first 320 items count as predictions during learning for the methods that ran online. The later 160 are the only comparison shared with application code and the larger peer. Never count a known teaching answer as a prediction.

The [collector](collect.py) requires the five verified device runs, the larger-model record, two host application processes on each of the four eligible sources, and the independent program. The output contains 44 sets of decisions at every step. Another six cover only the later requests. [Code on uncertain calls](fallback.py) adds five stronger controls. That combination pays for its original GPU requests and code preparation. Some combinations can exceed the adaptation budget. The [summary](grade.py) also calculates retrospective ceilings. Those require the correct answer to choose a response.

Use a new private directory for each output group. In the test command the reconstructed practice states are in `$PRACTICE/r1` through `$PRACTICE/r5` in the order alone, together, set, plain and retrieve. For both practice and the full stream, each directory contains the output of the [extraction](../readout/REHEARSE.md) in `divide`. Except for together, add the [learning record](../readout/RUN.md) in `fit` and two fresh processes applying those files in `after` and `repeat`. The inputs for the large peer are identical to the [pinned book](../peer/PLAN.md). Reconstruct [the code control](../ordinary/README.md) once. From the parent directory run

```sh
shasum -a 256 -sc assessment/FREEZE.sha256
python3 -B assessment/test.py "$BUNDLES" "$BOOK" "$PRACTICE"
python3 -B assessment/collect.py "$BUNDLES" "$BOOK" "$RUNS" "$CODE" "$NEW/predictions.json"
python3 -B assessment/fallback.py "$BUNDLES" "$CODE" "$NEW/fallback.json"
shasum -a 256 "$NEW/predictions.json" "$NEW/fallback.json"
```

Record those pins before the key is used. After filing the decisions, verify their hashes and run

```sh
python3 -B assessment/grade.py "$STREAM" "$NEW/predictions.json" "$NEW/fallback.json" "$NEW/results.json"
```

Cross-check the five unadjusted records against [the original contrast](../runner/contrast.py). A malformed answer appears as `?` for each missing field. It can never equal a known label. For such a row call the independent scorer's counting function with both positions present. Its command line rejects missing or malformed records, as it should. No denominator is reduced. Item and family comparisons are descriptive on this development stream. Do not use the largest number in a table of 55 configurations to authorize promotion.
