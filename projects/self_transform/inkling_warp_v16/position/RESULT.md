# Most of the gap followed the question

**Choosing question order from the user's corrections lost two later requests.** The fixed order got 128 of 160 right. The adaptive choice got 126, against a predeclared minimum of 136. Even a grader with the answers, allowed to pick the better of the two orders separately for each field of every later item, could recover only 131. Stop the ordering policy. Retain the original demonstration history.

[Protocol](PLAN.md) · [Choices frozen from the first 320](choice.json) · [Complete counts and jobs](score.json) · [Two-job check](position-practice.zip) · [Reversed recording](position-full.zip) · [Original recording](../resident/direct-history.zip)

## Did the second answer benefit from seeing the first?

Jupiter ran the same 20 jobs with the two questions and all examples exchanged. The table puts the answers back into the original question identities. Both answers have to be correct on an item.

| Stream | Order | Question 1 | Question 2 | Both | Gained / lost vs original |
| --- | --- | ---: | ---: | ---: | ---: |
| 320 while learning | Original | 271 | 285 | 243 | — |
| | Reversed | 266 | 274 | 228 | 17 / 32 |
| 160 later | Original | 136 | 151 | 128 | — |
| | Reversed | 136 | 148 | 124 | 3 / 7 |
| | Selected per job | 135 | 151 | 126 | 2 / 4 |
| 480 total | Original | 407 | 436 | 371 | — |
| | Reversed | 402 | 422 | 352 | 20 / 39 |
| | Selected per job | 406 | 436 | 369 | 2 / 4 |

On the later requests, question 2 led by 15 when asked last and by 12 when asked first. Averaging over positions gives a 13.5-answer identity difference and a 1.5-answer benefit from coming last. While learning those contrasts were 11 and 3. Moving each question later changed its correct count by −5 and +11 while learning, then 0 and +3 on later requests. The test required later improvement on **both** questions. The positions of the wording and feedback also changed. This comparison cannot attribute a change to conditioning on an earlier answer alone.

The two orders agreed on 149 of the 160 complete replies. Reversing helped two jobs, harmed four and tied fourteen. The rule reversed ten jobs after feedback, helped one, harmed two and tied seventeen. Taking each answer from its earlier position produced 125 complete successes and taking each from its later position produced 127. Both require two histories. The separate small correction scored 241 then 132 on the original order and 224 then 124 on the reverse. The primary rule used only ordinary answers.

## Costs and preservation

Both private processes ran the same resident layout and 3,000-token thread. Reversing kept 25,153 counted input tokens, 21,235,000,656 peak tracked device bytes, 2,983,371,580 host history bytes after learning, 35,027 lesson bytes and 297,600 optional correction bytes. The maximum learning subtotal over sixteen feedback turns was 12.23 seconds per job, or 33.04 seconds including ordinary replies. The reversed worker took 1,009.07 seconds. Its median warm load took 55.81 ms, later request 1.23 s, one deleted lesson rebuild 20.28 s and final recovery 1.90 s. All 20 repeats, both fact checks, conversation and expert digests, and service checks held. The run released its lease. Per-job costs are in the recording's `audit.json`.

The two recorded workers together cost 2,018.44 seconds. Their largest summed adaptation subtotal for one job was 24.04 seconds. They ran serially. Simultaneous memory or live timing of the adaptive policy was never measured. This development result cannot confer Rung 3.

## Replay the checks

Start in the parent directory with a fresh scratch directory `$OUT` and [Inkling's tokenizer and the original build inputs](../resident/BUILD.md). The original on-device check also verified raw observations and private files before exporting the recorded hashes.

```sh
shasum -a 256 -c position/RESULT.sha256
shasum -a 256 -c position/FREEZE.sha256
python3 -B position/test.py "$TOKENIZER"
python3 -B rebuild_open.py "$OUT/data"
python3 -B records.py open position/position-practice.zip "$OUT/practice"
python3 -B position/check.py "$OUT/practice" "$OUT/practice.json" "$TOKENIZER" --small
cmp "$OUT/practice.json" "$OUT/practice/audit.json"
python3 -B records.py open position/position-full.zip "$OUT/full"
python3 -B position/check.py "$OUT/full" "$OUT/full.json" "$TOKENIZER"
cmp "$OUT/full.json" "$OUT/full/audit.json"
python3 -B position/check.py position/position-full.zip "$OUT/score.json" "$OUT/data/truth.json" --grade
cmp "$OUT/score.json" position/score.json
```
