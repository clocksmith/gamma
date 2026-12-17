# Rechecking the 20 jobs

**Count a request only when both project decisions match.** The tools here implement the [frozen assessment](../assessment/PLAN.md). Their presence alone says nothing about the result. The 320 earlier requests and 160 later requests are development material. The data for independent promotion are outside this study.

## What is checked

* The [archive builder](publish.py) selects the separately authored materials, programming record, model inputs and prediction records by name. It reconstructs the accepted case set and chronological split from the original sheets. Rejected examples never count. File checks include the unchanged brief, source hashes, accepted judgments, approved order and exact grading key.
* The [recount](recount.py) verifies the recorded device events, service guard observations, repeat choices, two removals per history with examples and the larger peer. It reruns the application rules and the preselected fallback on the actual requests. It rebuilds the ledger from the four sets of stored application records and the input decisions. It compares two passes of the independent scoring function, once on five device methods and once on all 55 comparisons.
* The [combined check](verify.py) also verifies the correspondence between the 40 project files and the source approvals, compares both devices on the same cases, and scores each recorded change to the label assignments. It regenerates [the tables](cards.py) and [the offline page](view/build.py). Hashes bind the source data. Reading recorded choices cannot reproduce new physical timings or independently validate model arithmetic.
* The host records contain hashes and model decisions. They exclude learned payloads, activations, the base checkpoint and the six rows used to reconstruct allowed scores. A fresh device run requires the private research environment and authorizations in the [build instructions](../BUILD.md).

## Before opening the results

From the version directory, the following checks require only the separate toy recording and synthetic test inputs. They never open the development judgments.

```sh
python3 -B scoreboard/test_unpack.py
python3 -B bridge/score_transfer.py --practice
node --check scoreboard/view/view.js
node --check scoreboard/view/test.cjs
```

The [comparison rules](../PLAN.md), [learners](../readout/FIT.md), [larger model](../peer/PLAN.md), [paired corrections](../pairing/PLAN.md) and [transfer protocol](../bridge/PLAN.md) govern the interpretation. Record all predictions and their digests before invoking any grading command. Only the last 160 requests are common to all methods. A separate process reopens the learned files before predicting them again. Changing observed run time between checks is expected.
