# How accurately do the programs reconstruct a public adapter update?

Each entry gives the mean relative Frobenius error on the learned update after executing the actual program. Lower is better. Each site has nine adapters. All packets are 21,760 bytes at each site. Layer 11 was reserved for transfer. The adapters themselves occur in all three columns.

| Decoder and realization | Layer 17 | Layer 23 | Layer 11 |
|---|---:|---:|---:|
| Rank 8 at four bits | 40.4509% | 31.2522% | 45.8834% |
| Rank 4 at eight bits | 47.1669% | 33.0512% | 54.0646% |
| Adaptive uniform | 37.3984% | 27.1813% | 42.5796% |
| Adaptive scalar | 35.2536% | 25.0086% | 40.3315% |
| Vector | 34.8962% | 24.7945% | 39.9397% |
| Vector + field turn | 34.7533% | 24.6471% | 39.8331% |
| Vector + live turn | 35.1061% | 24.9997% | 40.1679% |
| Phase alphabet | 34.6482% | 24.7243% | 39.6941% |
| Phase + field turn | 34.5320% | 24.5776% | 39.5917% |
| Phase + live turn | 34.8789% | 24.9303% | 39.9108% |

The [decision rule](DECISION.md) chose **Phase + field turn** using 17 and 23 only. On layer 11, 1/7 publisher groups achieved at least 1% relative improvement against the best eligible control on each matrix. Geometric test passed **no**. In the paired realization check, the live lift beat field-only translation in 0/7 groups. Test for rotating the original weights passed **no**.

## Transfer by publisher

Positive means less error. The first column uses the selected alphabet against the strongest non-phase-alphabet control for each target. The second compares live to field-only for the same turned phase packet. Ratios are geometrically averaged within publisher.

| Publisher | Alphabet improvement | Live improvement |
|---|---:|---:|
| sergiogmn | +0.851% | -0.381% |
| AtomicChat | +1.312% | -0.909% |
| harness-hub | +0.566% | -0.934% |
| Chris0105 | +0.791% | -1.769% |
| Asilarkness | +0.498% | -0.149% |
| nielsr | +0.361% | -0.814% |
| Episte | +0.846% | -0.343% |

## Every matrix

Phase uses counts individual left or right factors using a concentric or twisted alphabet. The rates count bits per real coefficient, allocated in order of singular value. Trailing omitted terms are suppressed. Turned heads counts nonzero head angles in the turned phase packet. Each adapter link includes the fits, per-sweep losses, individual hashes and timings.

### Layer 17

| Source | Best control | Control | Chosen | Phase uses | Rates | Turned heads |
|---|---|---:|---:|---:|---|---:|
| [sergiogmn](measured/17/01.json) | Vector + field turn | 15.0079% | 14.8210% | 12/26 | 6433332221111 | 22 |
| [AtomicChat](measured/17/02.json) | Vector + field turn | 17.9040% | 17.7712% | 8/26 | 6443322221111 | 22 |
| [harness-hub pi](measured/17/03.json) | Vector + field turn | 41.5508% | 41.4109% | 7/30 | 533322222221111 | 20 |
| [harness-hub codex](measured/17/04.json) | Vector + field turn | 44.3412% | 44.0023% | 11/32 | 4333222222211111 | 21 |
| [harness-hub opencode](measured/17/05.json) | Vector + field turn | 49.0867% | 48.7539% | 13/30 | 433332222221111 | 21 |
| [Chris0105](measured/17/06.json) | Vector + field turn | 27.4506% | 27.2802% | 10/24 | 644332222211 | 19 |
| [Asilarkness](measured/17/07.json) | Vector + field turn | 48.8834% | 48.5601% | 9/32 | 4333222222211111 | 19 |
| [nielsr](measured/17/08.json) | Vector + field turn | 52.6901% | 52.4980% | 11/30 | 433332222221111 | 24 |
| [Episte](measured/17/09.json) | Vector + field turn | 15.8648% | 15.6899% | 11/24 | 643333222211 | 20 |

### Layer 23

| Source | Best control | Control | Chosen | Phase uses | Rates | Turned heads |
|---|---|---:|---:|---:|---|---:|
| [sergiogmn](measured/23/01.json) | Vector + field turn | 6.0633% | 6.0311% | 8/22 | 65433322211 | 22 |
| [AtomicChat](measured/23/02.json) | Vector + field turn | 10.4529% | 10.3493% | 6/24 | 653332222211 | 20 |
| [harness-hub pi](measured/23/03.json) | Vector + field turn | 31.2506% | 31.1804% | 11/30 | 633222222221111 | 19 |
| [harness-hub codex](measured/23/04.json) | Vector + field turn | 36.4549% | 36.3598% | 9/30 | 633222222221111 | 21 |
| [harness-hub opencode](measured/23/05.json) | Vector + field turn | 31.8276% | 31.7896% | 12/26 | 6333222222221 | 19 |
| [Chris0105](measured/23/06.json) | Vector + field turn | 21.7942% | 21.6345% | 12/24 | 633333322211 | 22 |
| [Asilarkness](measured/23/07.json) | Vector + field turn | 19.3895% | 19.4281% | 5/30 | 633222222221111 | 24 |
| [nielsr](measured/23/08.json) | Vector + field turn | 51.8971% | 51.8504% | 7/32 | 5332222222211111 | 23 |
| [Episte](measured/23/09.json) | Vector + field turn | 12.6938% | 12.5750% | 5/18 | 655443221 | 23 |

### Layer 11

| Source | Best control | Control | Chosen | Phase uses | Rates | Turned heads |
|---|---|---:|---:|---:|---|---:|
| [sergiogmn](measured/11/01.json) | Vector + field turn | 16.4657% | 16.3256% | 9/26 | 6433322222111 | 19 |
| [AtomicChat](measured/11/02.json) | Vector + field turn | 17.5884% | 17.3578% | 10/26 | 6433322222111 | 22 |
| [harness-hub pi](measured/11/03.json) | Vector + field turn | 49.9926% | 49.6841% | 10/32 | 4333322222111111 | 18 |
| [harness-hub codex](measured/11/04.json) | Vector + field turn | 53.4041% | 53.1348% | 10/30 | 433332222221111 | 21 |
| [harness-hub opencode](measured/11/05.json) | Vector + field turn | 55.9968% | 55.6734% | 9/32 | 3333222222221111 | 21 |
| [Chris0105](measured/11/06.json) | Vector + field turn | 32.1700% | 31.9156% | 12/26 | 6333332222111 | 19 |
| [Asilarkness](measured/11/07.json) | Vector + field turn | 55.2614% | 54.9860% | 14/30 | 333332222222111 | 21 |
| [nielsr](measured/11/08.json) | Vector + field turn | 58.8923% | 58.6798% | 11/30 | 433332222221111 | 21 |
| [Episte](measured/11/09.json) | Vector + field turn | 18.7270% | 18.5685% | 11/22 | 64433322221 | 17 |

## Costs on the host reference

Median seconds over 27 projections. All fitting families share a table of starting responses. Live rows reuse the corresponding field fits. Application includes evaluation against a dense target. Reversal decodes the same packet, checks all intermediates, commits and checks the restored digest. Each pass covers one matrix. A single pass per projection gives no latency bound.

| Arm | Fit after common work | Apply and measure | Undo | Expanded factors (max B) | Alphabets (B) |
|---|---:|---:|---:|---:|---:|
| Rank 8 at four bits | 0.0026 | 0.0649 | 0.0425 | 344,064 | 0 |
| Rank 4 at eight bits | 0.0017 | 0.0645 | 0.0421 | 172,032 | 0 |
| Adaptive uniform | 0.0446 | 0.0657 | 0.0432 | 645,120 | 484 |
| Adaptive scalar | 0.0933 | 0.0655 | 0.0430 | 602,112 | 1,476 |
| Vector | 0.1443 | 0.0657 | 0.0432 | 688,128 | 12,916 |
| Vector + field turn | 0.1673 | 0.0656 | 0.0434 | 688,128 | 12,916 |
| Vector + live turn | shared | 0.1378 | 0.1154 | 688,128 | 12,916 |
| Phase alphabet | 0.2337 | 0.0657 | 0.0432 | 688,128 | 18,356 |
| Phase + field turn | 0.2712 | 0.0659 | 0.0434 | 688,128 | 18,356 |
| Phase + live turn | shared | 0.1378 | 0.1153 | 688,128 | 18,356 |

Median initial SVD and reference preparation 0.0436 s. Preparing candidate responses for all adaptive families together took 0.5857 s. 270 exact inverse checks. Elapsed time in the fitting process including the pinned source reads was 421.01 s. Its high-water RSS was 887,881,728 bytes on macOS. The reference intentionally keeps inputs to measure errors. No saved clean matrix enters the inverse.
