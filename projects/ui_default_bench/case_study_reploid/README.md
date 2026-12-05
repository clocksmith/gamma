# Case study: the Reploid React removal

Reploid's Poolday UI ran on React for a few days and was then ported to direct
DOM in one evening. This directory keeps the measurement that was taken at the
time, and a reproduction of it. It is a record of what one product shipped. It
is not the framework comparison: the builds differ in more than the rendering
library.

## Builds

| Label | Reploid commit | What it is |
| --- | --- | --- |
| `react` | `941da3574bdbd406b8f2c80b0e37dda37ff8feca` | The last build on real React |
| `vanilla`, first port | `ceeaf893aade5b873b9535f298c6b3830c98f541` | The direct-DOM port as first committed |
| `vanilla`, later | `4f15acc30` | Direct DOM on `main` when the reproduction ran |

The first two are the builds the original run measured; their bundle files
have the same Git blob hashes as the copies that run used.

## Original measurement

[original/bench.mjs](original/bench.mjs) and
[original/results.json](original/results.json), unchanged. Chrome 146, headless,
Linux, six alternating pairs.

| | React | First port |
| --- | --- | --- |
| Cold load to composer input | 313.0 ms | 270.6 ms |
| Script time during a 500-token stream | 82.1 ms | 151.4 ms |
| Heap after 20 thread switches, minus baseline | +0.25 MB | +2.53 MB |
| Frame interval, 95th percentile | 16.7 ms | 16.7 ms |

What that run could not show:

- It read the heap once, after 20 switches. One reading cannot tell a one-time
  cost from growth.
- It did not count DOM nodes or listeners.
- It typed by setting the input's value from script, so it did not measure
  keystroke latency.
- Its frame intervals sat at the display refresh interval in both builds.

## Reproduction

[reproduce.mjs](reproduce.mjs) is the original with paths taken from the
environment and the memory step changed to read the heap, node count and
listener count after each of six batches of 20 switches, with the same
collection and settling as the original. Chromium 145 (Playwright), headless,
on an Apple-silicon Mac, two alternating pairs per comparison.

**The machine was under heavy unrelated load (load average 16 to 40 on 8
cores) for the whole run. The timings below are not usable. Node and listener
counts do not depend on load.**

Counts after each batch of 20 switches, from
[the first-port run](reproduction/first-port-ceeaf893a.json) and
[the later run](reproduction/main-4f15acc30.json):

| Build | DOM nodes after batches 1 to 6 | Listeners after batch 6 | Heap after batches 1 and 6 |
| --- | --- | --- | --- |
| React | 1,852 every batch | 550 | 22.5 MB, 23.7 MB |
| First port | 29,410; 54,315; 79,335; 104,355; 129,490; 154,395 | 12,643 | 21.6 MB, 27.8 MB |
| Later direct DOM | 2,649 to 2,650 every batch | 357 | 18.5 MB, 18.9 MB |

Both runs of each build gave the same counts to within a few nodes.

## What this establishes

- The first direct-DOM port showed severe, sustained growth across 120 thread
  switches: about 25,000 more DOM nodes and 2,000 more listeners after every
  20. React, given the same script, did not grow.
- The direct-DOM build on `main` at `4f15acc30` did not grow in this run. It
  held more DOM nodes than the React build (about 2,650 against 1,852) and
  fewer listeners (357 against 550).
- The original run's +2.53 MB was the first 20 switches of that growth.

## What it does not establish

- Which object retained the nodes in the first port. That was not traced.
- Any timing comparison. The original timings came from one desktop machine,
  and the reproduction's timings were taken under load.
- Whether the growth would continue past 120 switches, or that a direct-DOM
  app cannot leak. One later build not growing in one run is all that was seen.
- Anything about React and direct DOM in general.

## Run it

```sh
REPLOID_ROOT=<reploid checkout with Playwright installed> \
BUILDS=<directory holding react/ and vanilla/, each with apps/poolday and shared> \
OUT=results.json BATCHES=6 node reproduce.mjs 2
```

Extract a build with `git archive <commit> apps/poolday shared | tar -x -C <dir>`.
