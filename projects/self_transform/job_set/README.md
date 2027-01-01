# Fresh items for the 40 screen jobs

**Any number of new, checked items for each of the 40 [helper-screen](../helper_screen/RESULT.doc.jsonl) jobs, for teaching and for testing.** The screen itself had 12 items a job and all of them have been graded.

```bash
python3 -B sample.py OUT --seed dev --count 24 --avoid FIT/requests.jsonl
```

This writes `requests.jsonl`, in the form the screen's workers read, and `key.json`. Items never repeat, never match a screen item and never match a file given to `--avoid`.

## How they were checked

- Four author sessions wrote a maker and a solver for each job under [one contract](GENERATE.doc.jsonl). They saw the 12 recorded answers.
- Two other sessions wrote a second solver for each job under [another contract](SOLVE.doc.jsonl), from the rule and the item texts alone. Those solvers match all 480 recorded answers, which also confirms the screen's keys.
- The two solvers agreed on every item in 6,000 draws from each job. The sampler stops if they ever disagree.
- [`check.py`](check.py) tests both. It first required 90% distinct items in 400 draws. Twenty jobs missed that because their items have few parts. The limit was the builder's guess. It now asks for 74 distinct new items, enough for the 50 teaching examples [the plan allows a job](../INTENT.doc.jsonl#rung-3-reversible-multi-task-specialization-pareto-tradeoff) and 24 test items. The smallest job has 88.

All authors were sessions of one model family.

## What they cannot show

**Ordinary code answers every one of these items.** The solvers here are the proof. Under the [rival table](../INTENT.doc.jsonl#standard-rival-table) no change to Inkling can qualify as a specialty on them. They suit questions about mechanism, such as whether a prepared edit lets Inkling give in a few tokens the answer it now reaches by thinking.

The makers and seeds are public. Draw a test set with a seed chosen after the method is frozen, and call it a development test.
