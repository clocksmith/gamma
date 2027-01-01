# Compact rollback worked. Specialization failed.

**Stop after the specialist comparison.** Neither program improved top-1 decisions over the untouched model. The two searches returned byte-identical programs. There is no evidence here that learning to select programs would help. B versus C was not run. The digit configuration stays closed.

[One-page frozen protocol](output/pdf/protocol.pdf) · [Search design](DESIGN.doc.jsonl) · [Scored decisions and gates](scores/verdict.json) · [Per-candidate development feedback and timing](fitted/receipt.json)

## What was tested

A CPU character model trained on 600,000 mixed German, Spanish and English positions predicts a letter or space from the previous two characters. We edited the actual 729 × 27 integer log-weight table. Each task got 100,000 training positions per language, 24,576 validation positions per language, eight candidate policies and eight validation calls per search within a five-second CPU budget. The search is an external algorithm. No language model generated instructions. This is a small specialization test, with no claim of transfer to a neural checkpoint.

The independent author sealed 384 unseen sentences per language and the independent judge froze scoring before program selection. Role separation used distinct contexts on one filesystem. No result was used to pick another program. Accuracy is pooled across characters. Corrected and broken count paired decisions against the untouched model.

| Held-out task | Decisions | Untouched | Fixed search | Full adapter | Program | Corrected | Broken | Net |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| German | 43,465 | 32.72% | 32.03% | 31.72% | 32.10% | 677 | 945 | −268 |
| Spanish | 62,538 | 32.99% | 32.72% | 32.66% | 32.68% | 726 | 920 | −194 |
| English retention | 35,709 | 31.61% | 32.35% | 32.41% | 32.31% | 989 | 738 | +251 |

The program changed 86 context decisions. Against base, German lost 0.617 percentage points (paired block interval −0.878 to −0.359), Spanish lost 0.310 (−0.469 to −0.154). Relative to fixed search it gained just 0.067 points in German and lost 0.035 in Spanish. English improved while active. The other target language regressed in each case, within the 1-point allowance on the held-out split.

**One edit helped and hurt.** After `id`, predicting `a` instead of `e` fixed 114 Spanish errors and broke 65 decisions. In English it fixed 3 and broke 31. After `is`, predicting a space instead of `t` fixed 22 German errors and broke 81. The same change fixed 140 English errors and broke 46. [Every context and true target](scores/transitions.json.gz) is available as compressed JSON, with label 0 for space and 1–26 for a–z. Decode a context with quotient and remainder by 27.

## Why the two programs coincided

Target-only greedy edits had genuine development headroom. German improved by 2.80 points but English fell 7.79 and Spanish fell 7.37. Spanish improved by 4.85 points but English fell 9.32 and German fell 9.80. Those candidates failed the active retention rule. Only the equal-language mixtures satisfied the German validation limits. No Spanish candidate satisfied both. The frozen fallback used the smallest violation for diagnosis.

Every method selected the same mixture setting for both tasks. At beta 2, twice the average of the two other languages gives them exactly the target's weight. The target identifier then has no effect. The unrestricted smoothed adapter and fixed search also returned identical policies across tasks. This is evidence against the tested grid and selector under a simultaneous retention constraint. It does not establish that reversible edits cannot specialize a model, or that an unrestricted adapter lacks task signal.

## What undo cost

The selected packet is **200 bytes** including its 8-byte header, all 48 instructions, locations and strengths. It changed 1,092 weights. Even storing only the original values at those locations would take 2,184 bytes, excluding indices. The full state is 39,366 bytes. The packet uses 0.51% of that. All 48 intermediate inverse hashes and final bytes matched for both selected programs. There is no per-edit undo log. The separate hashes, verification copy and timing arrays are evidence only. Retaining another model or a dense task table is unnecessary for the inverse.

| Warm median of 40 means, ns | Apply | Reverse | Copy out | Restore copy |
|---|---:|---:|---:|---:|
| Mixed-block stress packet | 1,182 | 1,223 | 456 | 465 |
| German selection | 796 | 798 | 463 | 464 |
| Spanish selection | 784 | 788 | 457 | 461 |

The same packet was timed twice. Copying to a preallocated slot and restoring it was faster than applying and reversing. For choosing an undo strategy after an identical forward edit, compare reverse against copy out plus restore. These are short, hot-cache measurements on Apple Silicon with Apple clang 17 at -O3. Each group contains 500 samples after 1,001 warmups. A full adapter has 39,366 bytes of weights. A top-1 lookup policy takes only 729 bytes uncompressed. No universal memory or latency claim follows.

Search time in milliseconds for German / Spanish was 179.03 / 180.33 for composition, 2.11 / 1.97 for fixed and 1.31 / 1.26 for full adaptation. These share a budget ceiling and feedback, with substantial differences in realized CPU cost. CPU only, zero paid spend.

## Reproduction

Use Python 3.13, NumPy 2.2.3, a C11 compiler and a little-endian CPU. Run `./replay.sh` for offline checks of hashes, application, rollback, scoring, uncertainty and negative controls. It uses aggregate counts only. Timing samples are recorded, not expected to reproduce exactly.

For a full CPU reconstruction run `./fetch.sh` once for the public treebanks, or supply the nine pinned text files under corpus. Then run `./replay.sh --full`. The script uses an isolated directory and compares all fitted packets, decisions, transitions and final scores. No weights or paid APIs are downloaded. [Source hashes](SOURCES.sha256), [mechanical freeze](MECHANISM.sha256), [search freeze](SEARCH.sha256), [pre-score policy hashes](POLICIES.sha256).

Universal Dependencies release 2.15 provided the [English EWT](https://github.com/UniversalDependencies/UD_English-EWT/tree/r2.15), [German GSD](https://github.com/UniversalDependencies/UD_German-GSD/tree/r2.15) and [Spanish AnCora](https://github.com/UniversalDependencies/UD_Spanish-AnCora/tree/r2.15) corpora. See the linked treebanks for contributors and source terms. Raw sentences are excluded from this package.
