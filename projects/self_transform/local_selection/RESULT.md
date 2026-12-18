# The internal reader tied the simpler local selector

**Both methods got 141 of 160 requests right. Using Inkling's internal states instead of its score margin repaired three requests and spoiled three others.** Keep the margin rule as the comparison for [intervention](../GOALS.md#g2-intervention). The internal reader missed the [frozen screen](PLAN.md). Self-Transform stays at Rung 2.

Each of 20 jobs supplied 16 confirmed examples and eight later requests. A request counted only if both decisions were correct. The existing confidence warning flagged 55 requests, including 28 of the 32 original errors. All selectors kept the other 105 answers unchanged. The unconditional rules row shows how rules performed alone.

| Policy | Correct /160 | Changed | Repaired | Spoiled |
| --- | ---: | ---: | ---: | ---: |
| Inkling with examples | 128 | 0 | 0 | 0 |
| Rules alone | 110 | 64 | 21 | 39 |
| Rules on every warning | 134 | 34 | 18 | 12 |
| Margin, whole answer | 138 | 22 | 14 | 4 |
| Calibrated, whole answer | 138 | 23 | 15 | 5 |
| Internal, whole answer | 138 | 23 | 15 | 5 |
| Margin, per decision | 141 | 22 | 17 | 4 |
| Calibrated, per decision | 140 | 23 | 17 | 5 |
| Internal, per decision | 141 | 23 | 18 | 5 |

Changes, repairs and losses are relative to Inkling with examples. On seven requests the internal selector differed from the margin selector. Each won three and both missed one. Against calibration, the internal selector fixed two and lost one. Dropping one job at a time left a net advantage of -1 to +1 over margin and 0 to +2 over calibration. The screen required at least two more correct requests than each rival and a positive lead after every omission.

## Why the available choices matter

With the warning fixed, a chooser that already knew the correct answers could reach the following totals.

| Allowed output | Inkling and rules | Also allow Qwen with the same examples | Extra correct |
| --- | ---: | ---: | ---: |
| One whole answer | 146 | 151 | 5 |
| Pick each decision separately | 149 | 152 | 3 |

The [historical margin rule](../inkling_warp_v16/consult/FALLBACK.md) already combined local decisions correctly on all three requests that neither local answer solved in full. Two were previously counted as unique Qwen rescues. Only three still required Qwen among these sources. On all three, both local methods agreed on the wrong answer. A policy that only consults on local disagreement would miss them all.

Of the margin rule's 19 remaining misses, four fell outside the warning, eight could be repaired with existing local choices, three required Qwen and four remained wrong even with all three sources. These are hindsight counts. A consultation must earn its cost against the actual local policy, including the risk of spoiling an answer. No consultation ran here.

## Regime audit and costs

The 20 jobs are familiar and leave just eight possible local gains under the warning. Stop varying cutoffs on them. The first historical cutoff at 141 was selected after seeing these outcomes. All 160 of its recorded answers matched. The internal score came from a learned sketch of six vectors. This replay cannot isolate disagreement across individual recurrent passes. Neither reader trained on the 160 grades. The rule author had already seen all teaching labels, so the selector never trained on the rules' perfect teaching fit.

- The [resident recording](../inkling_warp_v16/resident/RESULT.md) took 1,009.36 seconds including both outputs, repeats and checks. It used 21.24 GB of tracked device buffers at peak and 2.98 GB of history after feedback. The reader added 14,880 bytes per job, or 297,600 across 20 jobs. Replaying with one job at a time preserved every choice. Physical undo was outside this test.
- [Preparing the rules](../inkling_warp_v16/RULES-RESULT.md) took 1,145.67 seconds and 73,064 source bytes. A separate CPU run evaluated the final 160 in 4.59 ms after loading. The [host timing](timing.json) here covers reading and validating the stored inputs and then replaying all policies together. These measurements do not establish end-to-end latency or a cost advantage.

## Reproduce

The [input pins](INPUTS.sha256) and plan were committed at `77447e493` before scoring. From this directory use Python 3.11 or newer with the standard library. The independent script reads the pinned Git history and needs commit `01b45c5c7` locally.

```sh
shasum -a 256 -c -s INPUTS.sha256
shasum -a 256 -c -s RESULT.sha256
python3 -B -S -m unittest -v test_pilot
work=$(mktemp -d)
python3 -B -S predict.py "$work/run"
python3 -B -S grade.py "$work/run"
for name in predictions.jsonl grades.jsonl summary.json
do
  cmp "$name" "$work/run/$name"
done
(cd ../inkling_warp_v16 && python3 -I -S -B ../local_selection/independent.py)
```

The [independent scorer](independent.py) reconstructed all nine answer sequences directly from the archives and matched the chronological SHA-256 digests in [the summary](summary.json). It additionally prints plain Qwen for context. Only the matched examples arm enters the reported ceilings. Inspect the [predictions](predictions.jsonl) and [grades](grades.jsonl) by request ID. This is an independent recount of existing development records, with no new model execution or blinded result.
