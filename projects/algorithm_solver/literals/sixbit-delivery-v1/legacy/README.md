# Application evidence on previously studied inputs

These checks reconstruct prior development evidence and qualify the new source transformations against published executable cases. All filesystem paths resolve from a Gamma checkout. `input-lock.json` pins input data and owning implementations. The two archive studies use their original, individually specified formats. Their byte totals cannot be pooled with each other or with the newly frozen delivery format.

| Study | Full denominator and result | Interpretation |
| --- | --- | --- |
| Six-bit WGSL | Two selected corpora. All eight artifacts reproduced byte-for-byte. Six-bit no-escape used 3,749 and 5,890 bytes against 4,388 and 8,100 for the seven-bit reference. Six-bit escape used 3,711 and 5,277. Aggregate zstd used 937 and 1,436. | A no-escape width constraint can be satisfied on both. On this archival format the escape and zstd references used fewer bytes. The aggregate zstd stream has different random-access properties. |
| Minimum labels at fixed token count | Optimal solver status on 24/24 previously exposed seeded batches of 2, 4, 8 and 16 files. Allowing alternative shortest paths lowered active labels in 23/24 and serialized bytes in 3/24, saving 100 bytes in total. No batch newly reached 64. | Sharing entries at equal token count is already achievable with ordinary integer programming. Each parse and reconstructed byte is checked. The optimum status is solver-reported. |
| Parallel verification of stored proofs | Five uncompressed certificates, three repetitions each at 1/2/4 workers. Identical certified bounds: 65, 71, 79, 73, 25. Historical median 6.66/5.06/3.57 s, repeat 7.95/6.56/4.83 s. | Simultaneously checking separate proofs improved four-worker batch wall time 1.86x in the original run and 1.64x in this repeat. Timings include process startup; machine contention was uncontrolled. The test did not measure parallel speed for a single certificate. |
| Executable source rewrites | The matched 80 original JS programs, 8,412 cases. Canonical parameter changes in 78/80, Terser changes in 79/80, and one reflective file passes through unchanged. All programs and cases pass for original, canonical naming, Terser and **every offered palette**. In total 41,522 case executions across 393 distinct program variants. | The finite published oracles checked returns and input effects and fresh executions matched original observations. This is development evidence for these transforms, independent of which palette the tokenizer eventually chooses. Production package behavior and full language equivalence remain open. |

## Replay

From this directory run the following commands. The byte/rank checks require Python, NumPy, SciPy and the `zstd` command. The behavior checks use Node and the locked dependencies of the sibling rewrite comparison. Its original source pin must be present in Git or exported as specified by `b3-dict64-transfer-v1/cohort_loader.py`.

```sh
python3 replay.py wgsl
python3 replay.py subset
python3 replay.py cpu
npm ci --prefix ../rewrites --ignore-scripts
python3 behavior/verify.py --out /tmp/sixbit-legacy-behavior.json
```

Historical and new receipts live side by side. `prior-sha256.json` identifies the incoming reference scripts and result files before their paths were made portable. A second fresh behavior replay matched every non-timing field, including per-program source digests and outcomes. CPU answers and proof sizes are compared exactly while elapsed times are recorded anew. The subset replay compares decision fields exactly while excluding timing. The historical WGSL output digests cover the entire bytes including dictionary and per-file lengths. The behavior check executes the published Scale v2 JS harness with the existing cases and evaluation logic, on the original source bytes authenticated at `59ff04415ff2afd04ff2ed451340f4f02852bf18`. It uses temporary directories, stock Node and an eight-second subprocess deadline. This run did not use the earlier Linux kernel sandbox. The per-program receipt exposes changes, independent variant digests, errors, and full-denominator decisions.
