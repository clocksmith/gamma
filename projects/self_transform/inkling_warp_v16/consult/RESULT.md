# Keep the examples when there is room

**Choosing a method per job from its 16 earlier responses got 125 of 160 complete requests right. Simply keeping every job's examples got 128.** The selector corrected 12 requests and spoiled 15. It improved four jobs and worsened five. Eleven tied. This measures the [original selector](PLAN.md) on a 20-job development stream. It gives no reason to adopt that selector over the simpler full-history option.

[Choices frozen before scoring](BEFORE.md) · [Results per job](jobs.json) · [All decisions and charged costs](totals.json) · [Physical retrieval result](../RETRIEVE.md)

## What the selector knew

Each job had 16 original predictions before receiving its 16 confirmed answers. The chooser compared the sum of squared probability errors for the two decisions. It picked full history on nine jobs, four-example retrieval on six and plain answers on five. The global version picked full history for all 20. We recomputed the allocation from the earlier observations and reproduced the previously recorded file byte for byte.

The strongest change was in studio meeting setup, where the plain route gained three requests. The choice to omit examples for job 20 lost three. The selector tied the best of the three options in 13 of the 20 jobs. Even knowing each job's best path afterward could only reach 136. The larger opportunity lies in individual exceptions and in judgments the three methods all missed.

| Rule frozen on feedback | Both correct /160 | Final calls | Sum of selected times | Retained snapshots |
| --- | ---: | ---: | ---: | ---: |
| One method for everyone | 128 | 160 | 360.38 s | 6.416 GB |
| Primary, up to 20 job histories | 125 | 160 | 681.03 s | 3.183 GB |
| Up to five histories | 123 | 160 | 868.87 s | 2.010 GB |
| No job histories | 124 | 160 | 1,112.12 s | 0.542 GB |
| Rank by whole-request mistakes instead | 124 | 160 | 736.30 s | 2.595 GB |
| Permit different paths on the two questions | 124 | 248 | 1,024.52 s | 4.947 GB |

These are sums over the three separate physical trials. The primary choice would use 72 cached, 48 retrieved and 40 plain answers. One mixed deployment was not timed. Split calls keep their own original first answer when predicting the second. The estimates charge the entire observed time of each call, including state copies and feedback. Snapshot bytes exclude the model, text index, storage of corrections and temporary buffers. The chooser needed all three streams of initial responses. Including setup, feedback, repeats and recovery from all three traces brings its primary accounting to 5,754.80 seconds plus 41.84 ms for the initial chooser fit and external input preparation. Using just the [full-history worker](../CACHE.md) took 1,639.94 seconds. Even a smaller final set of histories incurred a large up-front cost.

## Hindsight bounds

| Hypothetical choice given the answer key | Three model methods | Also allow application rules |
| --- | ---: | ---: |
| Choose one method for each job | 136 | 138 |
| Choose one complete reply on each request | 146 | 155 |
| Select each question separately | 149 | 157 |

Among model methods, only the full history succeeded on ten requests, only the plain model on nine, and only retrieval on five. The model pool missed 14 together. Application code recovered nine of those. Five remained unsolved using whole replies. No routing mechanism has demonstrated the ability to identify those cases in advance. Selecting paths from the answers cannot justify a claim.

## Verification

Use the development key produced by [rebuild_open.py](../rebuild_open.py). Start in the parent directory. These commands write only to fresh destinations. The second check reconstructs all 1,280 choices in the pinned results from the original votes and allocations, without calling the selector.

```sh
python3 -B consult/assign.py receipts/queues new-assignments.json
cmp consult/assigned.json new-assignments.json
python3 -B consult/report.py receipts/queues new-assignments.json "$TRUTH" receipts/ordinary/predictions.json new-totals.json
cmp consult/totals.json new-totals.json
python3 -B consult/consequences.py receipts/queues new-assignments.json "$TRUTH" receipts/ordinary/predictions.json new-totals.json new-jobs.json
cmp consult/jobs.json new-jobs.json
python3 -B consult/test-result.py "$TRUTH"
```

The [larger peer](../giant/PLAN.md) and [trained adapters](../down/PLAN.md) are separate competitors. This constrained chooser cannot select a method that lacks comparable pre-feedback predictions. The [exploratory fallback to written rules](FALLBACK.md) remains stronger on this development set and ineligible for an unseen win.
