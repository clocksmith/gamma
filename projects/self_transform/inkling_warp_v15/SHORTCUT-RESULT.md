# A closer state estimate can produce a worse program

**The best of four predictors solved 4/16 functions. The three that removed over 40% of the missing state error solved zero.** All four lost at least one originally correct factual answer. Retire this way of skipping the third recurrent visit. It fails the [behavioral test](SHORTCUT.md) before timing.

## Where prediction failed

[The paired table](STATES-TABLE.md) separates three different questions. The first two use four validation requests with correct prefixes. Generation uses 16 other development requests.

* **Hidden states.** Giving each position the true target to project into its four available vectors could remove 44.23% of the normalized squared error relative to the plain exit. The angle predictor removed 42.54%. The channel-group predictor reached 48.31% because different groups can use different mixtures. Its result lies outside the restriction in the projection calculation.
* **Next token.** With correct prefixes the full graph got 160/163. Stopping at two visits got 151. The angle predictor fell to 89. The grouped predictor got 143 despite its smaller overall state error. The scalar recovered 152 while removing only 0.55% of the state error.
* **Complete behavior.** The angle predictor reached the 96-token limit on every request. The grouped predictor finished ten answers and none parsed. The scalar finished 14, six parsed, and four passed all 324 argument pairs. Its factual answers were all YES. It preserved the two functions that survived the [plain exit](EXIT-RESULT.md) and added cotton and wagon.

A mixture can be almost as good as this projection bound while sending the remaining network in the wrong direction. The experiment does not distinguish bad directions at the final prompt position from errors accumulated after generation starts. The bound is local to states and has no direct conversion to accuracy.

[The schedules and charging table](SHORTCUT-TABLE.md) include the original packet, framing and checksum. All four algorithms fit inside 16,384 bytes. All decoded with a smaller cache and emitted more tokens than the 671-token full Q/K/V run. Different lengths and single clocks preclude a paired speed estimate. No shortened specialist passed the factual gate, so there was no speed trial or refit.

## Evidence

The original full schedule matched before comparison. The full schedule with corrections reproduced the archived active probe logits, then returned to the exact checkpoint and original probe hashes after every predictor. Jupiter's fitting process peaked at 21,450,396 KiB. All grades came from the pinned Mars development grader. The [plain-exit receipt](EXIT-RESULT.md) accounts for a second session's early run. Counting both plain-exit processes and the four-predictor process uses about 29 minutes of the 45-minute allowance.

Run `python3 -B paths_report.py exit01 fit01` and `python3 -B state_report.py` for the two tables. The [worker events](receipts/fit01.jsonl), serialized schedules, Mars scores, sources and [hash manifest](SHORTCUT-RESULT.sha256) support the recount. Only the original training, validation and development inputs entered this experiment.
