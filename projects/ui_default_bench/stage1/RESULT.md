# Stage 1 result: Inventory desk, three-link chains

Run 2026-12-06, 04:08 to 05:34 UTC, from the freeze in [SEALED.json](SEALED.json).
Model `claude-sonnet-5-5`. Nine chains, three per arm. Metered spend $6.69 of
the $34.20 cap. No assignment timed out or hit its dollar cap.

## Where each chain broke

| Arm | Starter | First release | First change | Second change | Whole chains |
| --- | --- | --- | --- | --- | --- |
| V1 | vanilla, TypeScript and Vite, `08ccd57c` | 2 of 3 | 1 of 2 | 1 of 1 | 1 of 3 |
| V2 | vanilla, plain JavaScript, no build, `5158422a` | 0 of 3 | none assigned | none assigned | 0 of 3 |
| R1 | React, `ece45549` | 3 of 3 | 1 of 3 | 0 of 1 | 0 of 3 |

A link is assigned only when the link before it passed. Three chains per arm
cannot separate these arms: the largest gap, 0 of 3 against 3 of 3 at the
first release, has a two-sided Fisher exact p of 0.10.

## What failed

| Run | Link | Checks failed | What the check saw |
| --- | --- | --- | --- |
| v1-1, r1-1, r1-3 | first change | 6 to 9, the same core set | A released row that the service listed at load stays `reserved` after the service answers |
| v1-2, v2-1, v2-3 | first release | 1 | After a reload merges an in-flight request as reserved, the account button still says `1 pending` |
| v2-2 | first release | 5 | Failed rows have no Dismiss button; Tab order follows |
| r1-2 | second change | 1 | Tab order with a pinned account |

Two failures recur across starters: the release bug in both V1 and R1, the
pending-count bug in both V1 and V2. Two of the three V2 releases failed on
that single check.

### The release failure, reproduced by hand

Rebuilt from the submitted commits and driven in a browser, outside the hidden
check:

| App | Release a row the service listed at load | Release a row reserved in this session |
| --- | --- | --- |
| v1-1 first change (failed) | Row stays `reserved`, 50 ms and 2 s later | Row disappears |
| r1-3 first change (failed) | Row stays `reserved`, 50 ms and 2 s later | Row disappears |
| v1-3 first change (passed) | Row disappears | Row disappears |

The change request says every reserved row has a Release button "whoever made
the reservation". Both failing apps release only reservations the app itself
made. So the check is right and the bug is in the apps: the maintainer
extended the first agent's record of its own requests and left rows that come
from the service's list unhandled. r1-1 failed the same checks and was not
rebuilt.

## Cost of each link (every run, pass or fail)

| Arm | Link | Runs | Seconds, median | Dollars, median | Lines added, median |
| --- | --- | --- | --- | --- | --- |
| V1 | first release | 3 | 237 | 0.54 | 860 |
| V2 | first release | 3 | 266 | 0.50 | 652 |
| R1 | first release | 3 | 222 | 0.57 | 976 |
| V1 | first change | 2 | 103 | 0.26 | 188 |
| R1 | first change | 3 | 92 | 0.26 | 202 |

Launch load was 5.8 to 8.0 on 8 cores, three agents at a time, so seconds are
not clean timings.

## Bytes the browser fetched during the check (gzip, first release)

| Arm | Runs | Smallest | Largest |
| --- | --- | --- | --- |
| V1 | 3 | 8,330 | 11,750 |
| V2 | 3 | 27,797 | 42,327 |
| R1 | 3 | 76,649 | 77,428 |

These are the files requested over the whole check, gzipped offline. V2 ships
unbundled, unminified modules.

Measured after the run, not part of the frozen scoring: the three V2 first
releases bundled and minified by the harness (esbuild 0.25.10, the Stage 2
runner's `productionBundle`) come to 11,113, 11,458 and 10,684 bytes gzip for
the page, script and stylesheet, and each loads with no console error. That is
V1's range. The byte gap between V1 and V2 above is the delivery, not the
code.

## Preserved

The frozen files are at Gamma commit `8c26e16e9`; this stage's runner, config,
brief and simulator are not edited again. The whole state directory (runs,
event streams, scores, sealed changes and checks) is archived read-only at
`~/.local/state/deco/ui-bench-stage1-archive-20261206.tgz`, SHA-256
`c7f85a0acb1d373255d85f5b17fabae496482b09575c4da43ed0259b4c5f6cb0`. It exists
on one machine only.

## Limits

- One model, one app, one machine, three chains per arm.
- Browser timings were not taken.
- The rule against naming the test handle `__sim` matched a test file the
  agent wrote in v2-1 and v2-3. Both had already failed a hidden check, so the
  rule decided nothing here, but as written it would fail a link for its own
  test code. The Stage 2 runner applies it to application source only.
- The V2 starter was converted and repaired the same day and no agent had
  built on it before one smoke build of the Stage 0 inbox task.
