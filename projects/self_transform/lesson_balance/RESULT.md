# Confirmations preserved more correct answers at the same storage cost

**Keeping 97 confirmations averaged 103.07 correct requests out of 160. Keeping the 97 corrections scored 82.** The confirmation sets kept the same number of lessons in each of the 20 jobs. They did better on 13 jobs, worse on six and tied on one.

This [open CPU study](PLAN.md) uses the [plain Inkling reader](../inkling_warp_v16/PLAIN.md). A confirmation means both original choices were right. A correction means at least one was wrong. The reader adjusts advice after the model has read the request. It does not show the examples to the model. Self-Transform stays at Rung 2.

## The cost of changing a correct answer

| Feedback kept | Lessons | Bytes | Correct /160 | Repaired | Spoiled |
| --- | ---: | ---: | ---: | ---: | ---: |
| None | 0 | 5,760 | 101 | 0 | 0 |
| All corrections | 97 | 379,792 | 82 | 20 | 39 |
| Equally many confirmations | 97 | 379,792 | 103.07 | 7.93 | 5.86 |
| Equally many from either type | 97 | 379,792 | 99.20 | 11.73 | 13.52 |
| All confirmations | 223 | 865,648 | 106 | 9 | 4 |
| All feedback | 320 | 1,239,680 | 104 | 12 | 9 |

The two matched rows are exact expectations, rounded to two decimals. For each job we averaged every eligible subset at that job's correction count, then summed the 20 expectations. Each job had eight later requests. Repairs and losses compare with no lessons. Identifying corrections and confirmations required all 320 verified answers. A no-feedback system could skip that cost.

Keeping only corrections fixed the most mistakes but lost almost two correct answers for every fix. At equal storage, switching to confirmations gave up 12.07 repairs and prevented 33.14 losses on average. The net gain recovered 21.07 of the 22 answers lost relative to keeping all feedback. Job 03 went the other way, favoring corrections by six of eight.

Matching the counts rules out one explanation for the [earlier gap](../lesson_removal/RESULT.md). The examples still differ in content, labels and difficulty. A policy that ignores all corrections would discard valuable information on some jobs. Showing Inkling [four examples](../inkling_warp_v16/RETRIEVE.md) or [the complete history](../inkling_warp_v16/CACHE.md) scored 120 and 128 respectively. Neither history enters this reader.

## Why the effects of single deletions can mislead

In the earlier study, removing any of ten lessons fixed the same request. We assigned credit by measuring each lesson's contribution after every possible subset of the other 15, averaging equally over preceding counts and then over sets at each count. This Shapley calculation preserves the original chronological order inside every file.

| Lesson type | Total credit in complete requests | Average per lesson |
| --- | ---: | ---: |
| 223 confirmations | +9.31 | +0.0417 |
| 97 corrections | -6.31 | -0.0650 |
| Combined | +3.00 | |

The credits sum exactly to the three-request improvement from 101 to 104, with the same check in each job. These are retrospective contributions within this reader. The [exact fractions](credit.json) include every individual lesson in its original teaching order and the full curve for a uniform choice of lessons.

## Checks and costs

The [enumerator](sets.py) evaluated 65,536 sets per job, or 1,310,720 in total. It rebuilt the 40 original files, verified 500 observation hashes and matched all 3,200 earlier predictions. It recomputed the mean and scale separately for each retained set. The [original JavaScript operator](matched.mjs) agreed on all 37,904 complete predictions from the 4,738 pure sets at matched counts. The [independent scorer](independent.py) reproduced each job's exact counts and credits. The millions of subset comparisons reuse the same 160 requests.

The [first CPU run](run.json) took 5.50 seconds including preparation and compression. A second took 5.44 seconds and reproduced the compressed votes byte for byte. [Direct JavaScript verification](matched.json) took 28.07 seconds. Joint grading and independent comparison took 0.93 seconds. Peak RSS was 141,066,240 bytes during the first enumeration and 184,000 KiB during direct verification. These are offline costs on an ARM Mac using Python 3.13.2, NumPy 2.2.3 and Node 22.20.0. The original model run took 1,535.48 seconds. There was no new model inference or live recovery test.

## Reproduce

The [plan and source](FREEZE.sha256) were frozen at `9c87d90cc`. Regrade the [packed choices](votes.zlib) without weights or hidden states. Each job in ID order contains 65,536 little-endian 16-bit words in subset order. Bit zero of the subset keeps the first lesson. In a word, the low and high bytes store the first and second answers respectively, with the earliest request in the low bit of each byte.

```sh
shasum -a 256 -c -s INPUTS.sha256
shasum -a 256 -c -s FREEZE.sha256
shasum -a 256 -c -s RESULT.sha256
python3 -B -m unittest -v test_sets
python3 -B credit.py votes.zlib | cmp - credit.json
python3 -I -B independent.py votes.zlib
```

With the original private plain recording available as `PLAIN`, including `samples.f32` and `catalog/`, the following commands rebuild every choice and directly verify the matched comparison.

```sh
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
work=$(mktemp -d)
python3 -B sets.py "$PLAIN" "$work/run"
python3 -B credit.py "$work/run/votes.zlib" | cmp - credit.json
node matched.mjs "$PLAIN" "$work/run/votes.zlib"
```
