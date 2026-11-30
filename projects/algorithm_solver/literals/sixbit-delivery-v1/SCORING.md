# Delivery benchmark

Eight encoders used a single vocabulary trained on 1,000 JavaScript source files. We froze all three training-fitted menus before reading the bytes of any evaluation batch. Two known batches contain 100 distinct training files each. Four further batches contain 400 files from five repositories absent from training. Each batch has its own file index. All 288 scored encoder rows reproduced all 100 files in both archive regimes. Every zstd archive also passed random-access readback in reverse file order.

## What changed the result

| Total slots | Exact parse of BPE entries | Frozen ordinary selection | Frozen rank-guided selection | Adapted ordinary selection | Adapted rank-guided selection |
|---:|---:|---:|---:|---:|---:|
| 64 | 722,835 | 749,870 | 749,870 | 660,057 | 660,057 |
| 128 | 589,888 | 585,976 | 585,976 | 555,802 | 555,802 |
| 256 | 522,495 | 522,495 | 522,495 | 522,495 | 522,495 |

Entries above are total token units on the 400 repository-disjoint files. An escaped byte uses two units, one escape and one literal. Frozen ordinary and rank-guided methods both lost to BPE at 64 slots. Allowing the ordinary selector to inspect each batch reduced its count by 89,813 units against its own frozen menu and by 62,778 against exact parsing with the BPE menu. The useful intervention in this panel was choosing entries for the files being delivered.

The two selectors produced identical menus at all 21 fits for the token objective and all 21 fits for the byte objective. With the full training set the E(0) span already included all 139 dimensions and admitted all 255 candidate entries. On unseen batches it admitted 220/223, 223/224, 222/224 and 232/237 of the appearing entries respectively. None of the changed proposals produced a different winning menu. Ordinary and rank-guided selection evaluated five proposals with ten full DP calls per token fit, or fifteen with thirty DP calls per byte fit. Both used the same DP and source bytes. The rank-guided method paid extra for its algebraic preprocessing. Its median charged phase cost exceeded ordinary selection by 0.089 seconds on each objective across these 21 fits. The primary pass rule failed. Every one of the five unseen repository clusters tied on the treatment contrast.

The byte objective at 64 slots selected a different ordinary menu. Frozen, this menu used 709,402 token units on unseen files, versus 722,835 for the exact BPE parse. Each of the five repositories contributed a decrease. This secondary observation illustrates why the training objective matters for transfer. The rank-guided method chose the same menu. No cross-language population inference follows from five JavaScript repositories.

| Unseen files, byte objective | Installed vocabulary | Standalone vocabulary |
|---|---:|---:|
| Frozen 64 | 561,201 | 561,705 |
| Adapted 64 | 529,231 | 529,849 |
| Frozen 128 or 256 | 536,058 | 537,638 |
| Adapted 128 or 256 | 508,698 | 510,133 |
| zstd 3 | 320,499 | 320,499 |
| zstd 19 | 306,082 | 306,082 |

The 256-slot upper bound permits an encoder to choose a smaller menu. The byte objective picked the same widths shown for 128. zstd used one independently decodable frame per file and no external dictionary. Even the best measured vocabulary archive required more bytes. For subset pruning alone at cap 256, tie-aware parsing saved one more ID than fixed-parse pruning on ESLint and stylelint, with unchanged token costs. Neither crossed an ID-width boundary. The tie-aware heuristic evaluates three deterministic reprioritizations. Its output has no claim to a minimum active union.

## Serialized evidence and reproduction

- [Evaluation contract](evaluation.json), [method](METHOD.md), [fingerprints](SHA256SUMS-DELIVERY-FREEZE), and [source panel](panel/manifest.json).
- [Training menus](evidence/models.json) include entries, merges, source hash, and three frozen plan sets. [Batch menus](evidence/adapted-plans.json) record adaptations separately.
- [Per-batch scores](evidence/observations.json) include standalone and installed archive SHA-256s, charged token units, escape counts, directory and dictionary bytes, packed frame bytes, padding, fit/encode timings, and contributions of individual repositories. Shared directory and vocabulary costs belong to the whole batch.
- [zstd controls](evidence/zstd.json) and [paired summaries](evidence/summary.json) include total costs and cluster-level contrasts. A separate [runtime receipt](evidence/run.json) records machine, wall time and process CPU. Wall times are an observation on a shared host.
- [Rewrite experiment](rewrites/PROTOCOL.md) and [raw scoring](evidence/rewrite.json) use the 64-slot frozen ordinary menu, then test alternative batch-specific menus and charge exact source recovery separately.

A standalone SBX1 archive contains its complete vocabulary. An installed archive requires the already-installed global byte entries, identified by SHA-256, and sends the complete local-to-global map. Both include path names, original file lengths, byte offsets measured from the start of the payload, an end offset and file padding. Training, CPU time, common decoder binaries and the shared vocabulary installation are separate from the installed-byte measurement. The static BPE comparator uses the declared lexical byte runs, singleton allocation and escape convention in METHOD.md. These controls evaluate a specific small byte alphabet; they are not measurements of a commercial model tokenizer.

The initial score took 26.77 seconds on an ARM64 Mac, including 2.70 seconds of BPE training and 3.60 seconds of shared menu fitting across the three caps. The maximum process RSS was approximately 57.7 MiB. The rewrite run is separate.

From this directory, use Python with NumPy, a C99 compiler, libzstd, and Node for the rewrite lane. The panel selector rehydrates exact source bytes from its pinned package archives. After provisioning the panel, the scorer can run with network access disabled. A separate output directory preserves the original timing and score receipts.

```sh
(cd panel && shasum -a 256 -c SHA256SUMS)
shasum -a 256 -c SHA256SUMS-DELIVERY-FREEZE
python3 panel/select_panel.py
python3 -m unittest test_archive test_method
python3 score.py --out /tmp/sixbit-delivery-replay
python3 verify_results.py --out /tmp/sixbit-delivery-replay
(cd rewrites && npm ci --ignore-scripts && node test.cjs)
python3 score.py --rewrite-only --out /tmp/sixbit-delivery-replay
python3 verify_results.py --out /tmp/sixbit-delivery-replay --compare-recorded
```

A replay may have different timestamps and durations. Its chosen menus, token counts, byte sizes and archive digests are deterministic at the recorded codec versions.
