# Reading the evidence separately

The unedited Q16 model answers the same fixed list of factual questions about every case in a task. A Boolean function combines the answers. Every result below is developmental.

| Task | Raw / 32 | Decomposed / 32 | Raw pairs / 16 | Decomposed pairs / 16 | Four-shot pairs | Eight-shot pairs |
|---|---:|---:|---:|---:|---:|---:|
| S1 | 19 | 22 | 5 | 8 | 5 | 14 |
| S2 | 18 | 24 | 3 | 9 | 2 | 5 |
| S3 | 23 | 25 | 7 | 9 | 15 | 16 |
| S4 | 16 | 14 | 0 | 1 | 4 | 4 |

Tasks with at least three extra complete pairs versus Q16: 2

Control passed.

| Task | Errors per factual question / 32 | All facts correct / 32 | Right decision despite errors | Order / 16 |
|---|---|---:|---:|---:|
| S1 | 4, 6 | 22 | 0 | 13 |
| S2 | 0, 0, 5, 3 | 24 | 0 | 15 |
| S3 | 10, 2, 5 | 20 | 5 | 13 |
| S4 | 17, 16, 11, 4 | 4 | 10 | 8 |

Question order follows [the frozen prompts](infer.py). Ordering uses the gap between the highest scoring YES and NO fact assignments. Exact decisions use individual fact signs.

| Task | Questions | Input tokens | CPU prefix nodes | Direct CPU seconds | Decomposed CPU seconds |
|---|---:|---:|---:|---:|---:|
| S1 | 64 | 5,340 | 1,742 | 32.87 | 85.43 |
| S2 | 128 | 10,068 | 2,346 | 27.52 | 110.27 |
| S3 | 96 | 7,763 | 2,314 | 25.79 | 108.85 |
| S4 | 128 | 12,780 | 5,488 | 27.17 | 256.20 |

These sequential CPU runs share identical prompt prefixes inside a batch. The cost includes model evaluation and excludes setup, tokenization and offline rule evaluation. It is unsuitable for a claim about live serving.
