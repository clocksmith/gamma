# Short weight edits helped motion but missed the posture gate

**Stop here.** Both dense adapters worked. A 200-byte program recovered 81.8% of the motion adapter's net improvement and 35.5% of the posture adapter's. The [frozen rule](PROTOCOL.doc.jsonl) required at least half on **each** skill. A single six-way softmax refit beat both programs on their respective skills. For this sensor problem, use that refit if replacing the head is practical. No B versus C, new search, scaling or Self-Transform Rung 3 claim.

## What the positive control established

The classifier sees smartphone measurements, with one six-way prediction per window. The motion specialist targets walking and stairs. The posture specialist targets sitting, standing and lying down. Each runs on the other skill too. Five people's data built the shared centroid head, ten more provided support, six other people provided validation, and nine different people supplied the official test. The strongest generalist uses the same fifteen fitting participants and all six labels. Each specialist sees the target triple during fitting and both skills during selection.

On [validation](validation/score.json), the motion adapter gained 23.76 percentage points and lost 0.39 on posture. The posture adapter gained 11.17 and lost 0.60 on motion. Both improved all six people. The programs recovered 91.2% and 66.4% on validation. All candidate choices and prediction rows were locked before opening the test. The previous character study's full adapter failed, so it could not distinguish a weak edit menu from poor task selection. Here there was useful signal for both tasks. The failure concerns this particular sparse selector and budget. It does not bound the best possible program.

## Sealed decisions

Corrected and broken refer to top-1 decisions relative to the untouched head. The last column counts previously correct windows lost on the other skill while this specialist was active. No specialist repaired any previously wrong cross-skill windows. Counts on the two target slices come from separate deployments of each specialist. There is no label-dependent switch.

| Motion, 1,387 windows | Correct | Accuracy | Fixed errors | Broke | Gain, pp | Lost on posture |
|---|---:|---:|---:|---:|---:|---:|
| Untouched | 1,003 | 72.31% | — | — | — | — |
| Updated centroids | 1,112 | 80.17% | 141 | 32 | 7.86 | — |
| One six-way refit | 1,304 | 94.02% | 351 | 50 | 21.70 | — |
| Full task adapter | 1,305 | 94.09% | 345 | 43 | 21.77 | 2 |
| Fixed ranking | 1,165 | 83.99% | 204 | 42 | 11.68 | 3 |
| Reversible program | 1,250 | 90.12% | 285 | 38 | 17.81 | 5 |

| Posture, 1,560 windows | Correct | Accuracy | Fixed errors | Broke | Gain, pp | Lost on motion |
|---|---:|---:|---:|---:|---:|---:|
| Untouched | 1,350 | 86.54% | — | — | — | — |
| Updated centroids | 1,364 | 87.44% | 31 | 17 | 0.90 | — |
| One six-way refit | 1,490 | 95.51% | 170 | 30 | 8.97 | — |
| Full task adapter | 1,491 | 95.58% | 170 | 29 | 9.04 | 4 |
| Fixed ranking | 1,401 | 89.81% | 91 | 40 | 3.27 | 0 |
| Reversible program | 1,400 | 89.74% | 121 | 71 | 3.21 | 0 |

Both programs improved eight of nine participants. Motion netted 247 of the adapter's 302 additional correct decisions. Posture netted 50 of 141, **21 short** of the required 71. On posture, reselecting locations fixed 30 more mistakes than fixed ranking and broke 31 more answers. The windows overlap. Nine people provide the relevant scale of replication. This is a screening result on a weak five-person base.

## Which decisions changed

- Motion recovered 163 walking windows called upstairs, including test row 80. It also mislabeled 27 previously correct upstairs windows as walking. Elsewhere it lost four lying and one standing window to upstairs. At row 430 a correct downstairs prediction became walking.
- Posture corrected 71 sitting windows called standing and 49 standing windows called sitting. It broke 22 sitting and 23 standing decisions in the opposite directions. All 26 new lying-to-standing errors came from person 10. Their lying score fell from 57/58 to 32/58. The adapter scored 58/58. This participant remains in the result.
- The same standing coefficient helps explain two predictions. Twelve of 48 moves lowered its weight on feature 51, `tGravityAcc-max()-Y`, from −12/256 to −1,092/256. At row 10 this feature added 1.318 to standing versus sitting, and the total margin moved from −0.270 to +0.054, correcting the answer. At row 1,106 it subtracted 3.887 from lying versus standing. The total margin fell from +0.297 to −1.582, breaking the answer. These are post-run decompositions of the actual linear scores. They do not establish that every error has the same cause.

[All test decisions](test/decisions.csv) use one-based source rows and label IDs 1–6 in order of walking, upstairs, downstairs, sitting, standing, lying. [Per-person results and every transition](test/score.json) · [Validation selections](validation/selection.json).

## Storage and effort

The shared int16 head is 6,744 bytes plus the common 4,488-byte input center. The dense task adapter changes only three columns, storable in 3,372 bytes, although the receipt saves each complete head. The two selected programs each contain 48 instructions and an eight-byte header, totaling 200 bytes. All four sparse packets replayed and reversed exactly at every step. Traces are audit material.

Repeated edits matter here. Motion touched 34 unique weights in 31 rows, posture 24 in 21. Using the [backup encoding measured on the old character programs](../compact_programs_v1/touched_backup/README.md), saved originals with uint16 addresses and a count would take **138 and 98 bytes**. Whole touched rows with addresses take 436 and 296 bytes. These are byte counts only. A backup needs the forward edits separately to apply the specialization. A resident forward packet needs no extra undo buffer. We did not time sensor rollback or claim it beats these smaller backups.

[CPU milliseconds](validation/cost.json) for four candidates including selection, motion / posture, were 188.84 / 433.46 for adapters, 98.86 / 112.24 for fixed ranking and 96.86 / 115.45 for programs. The single six-way refit search took 1,549.66 ms. Same validation-call and time ceilings per arm, different actual costs. No GPU or paid calls.

## Custody and replay

- [Protocol and scorer hashes](FREEZE.sha256) originated at `b82a6d8e71fc96982a3bad7182fec514c64f4649`. The first preflight rejected unsorted hash lines before validation. Commit `58029aebbf5b217495e2efbce9813baee6c52c01` sorted the same entries without changing any digest, code or rule.
- [Validation lock](validation/LOCK.sha256) at `1da3f51363b92c13d9a4ca6a5ee4e502dfaa2154` has SHA-256 `74431b938d34a569637740b38197a9b9b029c65eb1a363abee1069e935bdd6a2`. Separate agent contexts wrote the holdout loader and scorer. The archive hash and official split were fixed, with no label inspection by the author. All roles shared the filesystem.
- The official Anguita et al. [UCI HAR archive](https://archive.ics.uci.edu/dataset/240/human+activity+recognition+using+smartphones) stays outside Git. The [manifest](blind/manifest.json) binds the archive and members. The older timing study used training rows only. No new ridge evaluation was made.
- From this directory use Python 3.13.2, NumPy 2.2.3 and SciPy 1.15.2. For offline verification run the first three commands. Supply the pinned archive as `HAR` for the optional independent feature replay or full reconstruction. Only CPU timings and environment information are expected to vary on the recorded stack. No tuning on replay.

```sh
shasum -a 256 -c RECEIPT.sha256
./single -m unittest test_model judge.test_score
./single verify.py
./single verify.py "$HAR"
out=$(mktemp -d)
./single study.py validation "$HAR" "$out/validation"
./single study.py test "$HAR" "$out/validation" "$out/test"
cmp validation/selection.json "$out/validation/selection.json"
cmp test/decisions.csv "$out/test/decisions.csv"
cmp test/score.json "$out/test/score.json"
```
