# Faster local undo while the chat is unchanged

**Two lesson undos on Jupiter took a median 0.43 ms after the client stopped reloading an unchanged chat.** They previously took 171.97 ms. The full 46-command process went from 229.13 to 225.13 seconds. Startup and independent reconstruction of the conversation still dominate this short session.

[Plan](PLAN.md) · [Implementation](views.mjs) · [Diagnostic recording](guard-confirmed.zip) · [Teaching](quick-confirmed.zip) · [Second process](quick-reloaded.zip) · [Cost details](cost.json) · [Original client](../owner/RESULT.md)

A serialized client can tell when the GPU already holds the verified history. Every potential write invalidates that record **before** it starts, including attempts which fail. The next use requires a restore and full signature check. The trial first read back and checked every proposed reuse on the device. All 26 matched. The normal implementation then omitted those redundant reads. No other writer can be active.

## Same commands, different costs

In the teaching process all 46 command outcomes matched, including ten rejections. The 26 reused views included 16 successful commands and those ten rejections. Twenty accepted commands required history changes or restoration.

| Teaching process | Original | Diagnostic | Reuse |
| --- | ---: | ---: | ---: |
| Median successful reuse, 16 commands | 174.61 ms | 135.99 ms | 0.67 ms |
| Median status, 7 commands | 175.68 ms | 134.84 ms | 0.69 ms |
| Median undo, 2 commands | 171.97 ms | 138.13 ms | 0.43 ms |
| Median refreshed, 20 commands | 1,134.20 ms | 1,125.64 ms | 1,133.98 ms |
| Chat restores | 57 | 31 | 31 |
| History bytes written back for the chat | 15,384,870,912 | 8,367,210,496 | 8,367,210,496 |
| Startup | 116.82 s | 116.97 s | 117.16 s |
| Total including exit | 229.13 s | 228.54 s | 225.13 s |

Each avoided restore saved one 269,910,016-byte chat write, totaling 7,017,660,416 bytes. This counts logical transfers in the chat branch. The peak tracked device requirement remained 21,235,000,656 bytes. The effect on energy was not measured.

## Fresh process

The [second client](quick-reloaded.json) restored the approved 2,566-byte print lesson in 2.52 s after startup. The ten command outcomes and the original answers matched, including all three rejections. After a visible turn, removal retained the 3,064-token conversation. Independent reconstruction matched its state and both factual probes. The second process took 205.96 s against 209.55 s previously. It avoided seven chat restores and 1,897,758,720 bytes of writes. One reuse followed a completed visible turn and still required the new turn itself.

These are single serial sessions with the same scripted operator, Reploid scheduler and physical device. The savings apply to the unchanged local chat and are available to ordinary implementations. They do not show faster learning, remote activation, concurrent safety, better accuracy or a competitive advantage for a particular adaptation method. There was no service rollout.

## Check all five recordings

Run in the parent directory. This includes the [original pair](../owner/RESULT.md), [teaching transcript](quick-confirmed.json) and [diagnostic transcript](guard-confirmed.json). Each entry in `median_ms` gives command count, original median and revised median. The cost check verifies every per-process audit and counts before recomputing the comparison. The CPU tests separately check invalidation on errors.

```sh
shasum -a 256 -c quiet/FREEZE.sha256
shasum -a 256 -c quiet/RESULT.sha256
node quiet/test.mjs
python3 -B quiet/cost.py | cmp - quiet/cost.json
```
