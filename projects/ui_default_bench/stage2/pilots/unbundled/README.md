# Stage 2 pilot: the vanilla apps served unbundled

Status: **pilot, run 2026-12-10, outside the sealed study.** It answers one question the
[Stage 2 result](../../RESULT.doc.jsonl) left open. It changes no Stage 2 verdict.

## Question

Stage 2 bundled and minified each vanilla app before its browser timings, so that both starters
were measured as production builds. The vanilla starter itself has no build step. Served as
plain module files, is the vanilla app still ready sooner than the React app?

## Result

| Served as                       | Runs | Cold ready ms, median (min to max) | Typing delay p75 ms, median (min to max) | Files requested |
| ------------------------------- | ---: | ---------------------------------: | ---------------------------------------: | --------------: |
| Vanilla, bundled by the harness |   12 |             153.6 (125.0 to 161.7) |                      29.9 (28.4 to 31.0) |          3 to 4 |
| Vanilla, unbundled              |   12 |             160.5 (142.2 to 180.5) |                      29.4 (28.4 to 30.2) |        16 to 31 |
| React, its own production build |   12 |             210.9 (195.3 to 230.4) |                      29.7 (28.8 to 30.6) |               3 |

Unbundled, the vanilla apps were ready 6.9 ms later than bundled and 50.4 ms (24%) sooner than
React at the median. The unbundled and React ranges did not overlap. Typing delay did not differ.

Size of the same four finished vanilla apps, counted from their files:

| Served as                          | JavaScript files | JavaScript, raw | JavaScript, gzipped         |
| ---------------------------------- | ---------------: | --------------: | --------------------------: |
| Unbundled, each file gzipped alone |         14 to 28 | 81.1 to 119.9 KB | 26.0 to 39.6 KB, median 32.6 |
| Bundled by the harness (Stage 2)   |                1 |  27.3 KB median |              10.7 KB median |
| React (Stage 2)                    |                1 | 244.5 KB median |              76.4 KB median |

## Method

- **Apps.** The four `v2` and four `r2` apps at their submitted second-change commits, from the
  archive named in the [result](../../RESULT.doc.jsonl#raw-records) (its SHA-256 was checked).
- **Timing.** The sealed check's metrics run, alone: `check.mjs` with `--only` set to an id that
  matches no gate. The file's SHA-256 matches [SEALED.json](../../SEALED.json). Chromium through
  Playwright 1.58.0, Node 22.20.0, with the check's own 4x CPU throttle.
- **Serving.** A local server that behaves like the harness's: no compression, and
  `Cache-Control: no-store`.
- **Builds.** The bundle comes from the harness's own `productionBundle`. The React apps were
  rebuilt with the Stage 2 delivery steps; their gzipped JavaScript came within 60 bytes of the
  study's figures.
- **Order.** Three rounds over the four apps. Within an app the three variants ran back to back,
  in an order that rotates with the round and the app, so each variant ran first, second and
  third four times.
- **Machine.** The one that took the Stage 2 timings.

[pilot.mjs](pilot.mjs) is the script and [rows.json](rows.json) holds all 36 runs.

## Limits

- It is a pilot: nothing was frozen and no threshold was set before it ran. Twelve runs per
  variant, one machine, one day.
- Only the metrics run was executed, in a new browser each time. Stage 2 took its timings after
  the full check. The medians here are 10 to 12 ms higher than Stage 2's (143.4 and 199.2 ms).
- Load per core at the start of a run was 0.36 to 0.55. Three of the 36 runs started above the
  Stage 2 limit of 0.5.
- The server was on the same machine, so there was no network delay. Every extra file is a
  request, and over a real network the unbundled build would pay more than these numbers show.
  That was not measured.
- The unbundled build was slowest when it ran first in its group: median 174.9 ms, against 150.1
  and 160.5 ms in second and third place. Bundled showed the opposite (139.9, 157.6, 154.0), so
  four runs per place do not settle whether order matters.
- A three-run trial on one app came before the pilot and is not counted. Its first reading, on
  the unbundled build, was 401 ms; the other two were 220.3 (React) and 166.8 (bundled). It was
  the first browser launch of the session. An attempt before that produced no readings, because
  the pilot's server could not answer while the script waited on the check; that was fixed.

## Run it again

Extract the archive, build the four React apps with the Stage 2 delivery steps, then:

```bash
node pilot.mjs <extracted>/runs <extracted>/sealed/checks/editor/check.mjs out/rows.json 3 1,2,3,4
```
