# Keeping the first example of each answer pair

**Keeping one example of each observed answer pair cut saved history from 2.98 GB to 1.11 GB. Complete answers fell from 128 to 117 out of 160.** This shows the cost of a simple memory policy. The [next question](REGIME.md) concerns which examples have to be remembered.

[Comparison](COMPARE.md) · [Two-job practice](short-practice.zip) · [20-job run and scoring](short-full.zip) · [All examples on one shared chat](../branch/RESULT.md)

Each of the 20 jobs received the first labeled occurrence of each of its observed two-answer combinations, in arrival order. That rule uses only past feedback. These short job histories added 3,752 tokens to the shared conversation and role, including the job headers. All examples had needed 13,289. The original 3,000-token history remained fixed. The first decision was correct 135 times and the second 140 times.

| Rival | Both right | Short fixed | Short broke | Jobs up / tied / down |
| --- | ---: | ---: | ---: | ---: |
| Plain Inkling | 101 | 30 | 14 | 13 / 2 / 5 |
| Application code | 110 | 31 | 24 | 10 / 3 / 7 |
| Four retrieved examples | 120 | 11 | 14 | 5 / 6 / 9 |
| All examples | 128 | 11 | 22 | 5 / 7 / 8 |
| All examples plus two small output corrections | 132 | 9 | 24 | 4 / 6 / 10 |

Each row pairs the same later requests. The short method scored **117** in every comparison. The two output corrections in the final rival adjust the decisions after the model runs. No result here promotes an approach beyond development.

## Cost on Jupiter

The physical WebGPU worker started with the feedback already collected. The [earlier learning run](../CACHE.md) spent 1,075.44 seconds on those 320 interactions including updates. Here one process spent 678.94 seconds from start through checks. None of its 160 original requests overlapped provider activity.

| Measurement | Observed |
| --- | ---: |
| Model start / common history / role | 46.25 / 92.57 / 2.05 s |
| First request for each job, including setup | 8.401 s median, 172.61 s for 20 |
| Setup included above | 128.60 s total |
| Next seven per job | 2.150 s median, 2.489 s p95, 308.32 s for 140 |
| Job history load within requests | 41.92 ms median |
| Exact repeats / recovery | 45.09 / 2.87 s |
| Retained history buffers and token arrays | 1,107,258,936 bytes |
| Peak tracked device / sampled process RSS | 13.51 / 9.86 GB |

Saving history did not reduce the tracked device peak. Process RSS and device allocations can overlap. All 20 repeats matched. The original history, both factual probes with their full score hashes and the expert digest passed their checks. No answer was committed as a new chat turn.

## Recount

Use the same [worker inputs](ISOLATED.md) and rebuilt development key. Start in the parent directory with fresh destinations.

```sh
shasum -a 256 -c -s notes/SHORT.sha256
python3 -B notes/serve.py examples "$CACHE" "$SHARED" "$TOKENIZER" small all
cmp small/transfer.sha256 notes/short01.sha256
cmp all/transfer.sha256 notes/short02.sha256
python3 -B records.py open notes/short-practice.zip test-a
python3 -B records.py open notes/short-full.zip test-b
python3 -B notes/check_serve.py test-a small/inputs.json notes/short01.sha256 check-a.json
python3 -B notes/check_serve.py test-b all/inputs.json notes/short02.sha256 check-b.json --truth "$TRUTH" --queues receipts/queues
cmp check-a.json test-a/audit.json
cmp check-b.json test-b/audit.json
```
