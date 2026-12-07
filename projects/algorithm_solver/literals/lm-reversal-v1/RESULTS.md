# BITS Compute-Matched Small-LM Reversal Results

> Timing note: `bpe-K256` and `token-K256` ran uncontended under `mac-gpu` lease; `bpe-K4096` (306 mean steps) and `closed-K4096` (250 mean steps) experienced brief M3 GPU overlap during `04:06–04:11Z` after the 10-minute lease expired at `04:05:34Z`.

## Equal-Compute Held-Out Lossless Bits Per Byte (Lower Is Better)

| Arm | Params | Steps | Est. Raw MB Seen | CodeNet-Fresh BPB | CodeNet-Fresh2 BPB | Express BPB | Python Repo BPB | JS Repo BPB | Catalogue-Test BPB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `bpe-K256` | 842,624 | 723 | 4.35 | 3.4027 | 3.3529 | 4.0197 | 3.4492 | 4.1833 | 1.5165 |
| `token-K256` | 842,624 | 653.5 | 3.82 | 3.0532 | 3.0014 | 3.9166 | 3.5040 | 4.2030 | 1.6345 |
| `bpe-K4096` | 1,334,144 | 306 | 3.80 | 2.5850 | 2.5651 | 3.7812 | 3.5345 | 4.0575 | 2.0270 |
| `token-K4096` | 1,334,144 | 349.5 | 3.72 | 2.5872 | 2.5614 | 3.9121 | 3.4961 | 4.1689 | 1.9787 |
| `closed-K4096` | 1,334,144 | 250 | 3.16 | 2.6057 | 2.5829 | 3.7753 | 3.6442 | 4.0720 | 2.3401 |

## Equal-Step Checkpoint (`step=300`) Lossless Bits Per Byte

| Arm | CodeNet-Fresh BPB | CodeNet-Fresh2 BPB | Express BPB | Python Repo BPB | JS Repo BPB | Catalogue-Test BPB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `bpe-K256` | 3.6538 | 3.6066 | 4.1105 | 3.7043 | 4.3775 | 2.0749 |
| `token-K256` | 3.2954 | 3.2340 | 4.0040 | 3.7692 | 4.4065 | 2.2056 |
| `token-K4096` | 2.6007 | 2.5742 | 3.9271 | 3.5183 | 4.1954 | 2.0274 |

## Downstream 200-Prompt Python Line Completion

| Arm | Exact Match | AST Valid | Mean Similarity | Throughput (bytes/s) |
| --- | ---: | ---: | ---: | ---: |
| `bpe-K256` | 0.0% | 47.0% | 0.0699 | 204.7 |
| `token-K256` | 0.0% | 49.5% | 0.0618 | 232.2 |
| `bpe-K4096` | 0.0% | 20.5% | 0.1087 | 349.9 |
| `token-K4096` | 0.0% | 30.0% | 0.0963 | 282.1 |
| `closed-K4096` | 0.0% | 12.5% | 0.0993 | 179.3 |
