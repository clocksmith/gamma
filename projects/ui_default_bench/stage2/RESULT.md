# Stage 2 results: Panel Board Editor

Both starters completed all four runs. In the median final build, vanilla had
**10.7 KB of gzipped JavaScript** and React with React Compiler had **76.4 KB**.
Vanilla was ready **52–68 ms sooner**, short of the **100 ms minimum** set before
the test. No difference in typing latency was detected. The size difference held on this app;
the study did not establish that either starter was faster overall or easier to work with.

## What we did

We gave both starters the same shared panel editor to build, then requested two
changes. A fresh Claude Sonnet 5.5 assistant picked up the submitted code at each
step, without seeing the previous assistant’s conversation. Hidden automated
tests checked the build and both changes, with **66, 84, and 94** checks in order.
Later steps rechecked earlier behavior. A run advanced only after passing the
previous step.

The study ran on December 7, 2026, from the sealed freeze at Gamma commit
`dcc6a0550` ([SEALED.json](SEALED.json)). In the detail below, a **chain** is one
three-step run, and a **link** is one step. There were eight chains and 24 links.
Metered spend was **$12.80** of the $30.40 cap. No step timed out, no harness fault
was recorded, and no submission changed `packages/` or `tool/`.

## Arms

| Arm | Starter | Commit | Delivery |
| --- | --- | --- | --- |
| `v2` | `vanilla-web-starter` (plain JS, zero dependencies, no build) | `b4ec520b` | Harness `esbuild 0.25.10` production bundle |
| `r2` | `react_starter` (React 19 + TypeScript + React Compiler) | `a93843f2` | `npm install && npm run build && npm run build --workspace example` |

## Summary verdict against Stage 0 thresholds

Checked against the Stage 0 meaningfulness thresholds ([stage0.json](../stage0/stage0.json)):

1. **Shipped JS size — clears both bars for `v2`.** At the final handoff (`change2`), `v2` ships **10.7 KB** vs. **76.4 KB** gzipped JS (**7.1× smaller**, −86%), clearing both the `10 KiB` and `25%` bars at every link. Total gzipped size (HTML + CSS + JS) is **5.7× smaller** (14.0 KB vs. 79.4 KB).
2. **Browser speed (24 / 24 valid) — cold readiness fails the pre-run rule; no typing difference detected.**
   - *Cold readiness:* `v2` medians are 52.2–68.0 ms (27–34%) lower than `r2`, with non-overlapping min–max ranges at all three links. The difference clears the 10% bar and misses the 100 ms bar at every link. The rule written before any run requires **both**: at the Stage 0 freeze commit `29b91bcfd`, `CONTRACT.md:159` sets P2 (time to `ready`) as "100 ms or more and 10% or more", under a heading that says the thresholds were "Named before any scored run" and "proposed" (P1 typing likewise: 16.7 ms and 20%). `CONTRACT.md` was removed on December 5 (`ed658ed63`, "unrun runtime contract"), after the freeze and before Stage 2; [stage0.json](../stage0/stage0.json) keeps the same numbers without a combining rule. **Cold readiness therefore fails that pre-run reading at all three links.**
   - *Typing under 4× CPU throttle:* No difference detected (~29 ms p75 and ~33 ms p95 in both arms; medians within 0.3 ms at p75 and 0.4 ms at p95; misses both the `16.7 ms` and `20%` bars). Four builds per cell cannot show that the two are equal.
3. **Time and output tokens (25% preset bars), scored per link as [STUDY_PROTOCOL.md](../STUDY_PROTOCOL.md) defines them (`release` = shipping speed; `change1`, `change2` = iteration speed).** The protocol does not name a token type; output tokens are used, as in Stage 0.
   - *Wall time:* per-link medians `release` +9.0% (`v2` slower), `change1` −10.7%, `change2` −28.4%: **misses the 25% bar at `release` and `change1`, clears it at `change2`.** Agent coding ran under concurrent host load on the Linux build machine, and the arms build differently (see Limits), so the `change2` result is weak evidence. For reference only, total chain wall time per surviving app was `948.2 s` vs. `953.5 s` (−0.6%); the whole chain is not a protocol measure.
   - *Output tokens:* `v2` used fewer median output tokens at every link (`release` −9.1%, `change1` −11.1%, `change2` −17.7%; −11.6% across summed link medians) — **below the 25% bar at every link**.
4. **Spend (no preset bar) — direction toward `v2` (`n = 4`), not an established result.** Total spend was **$6.07** (`v2`) vs. **$6.73** (`r2`) (−9.8% overall), with `v2` cheaper in 3 of 4 paired rounds—well within chance at `n = 4`.
5. **Survival — does not separate the arms.** Both arms went **4 / 4** whole chains (12 / 12 links each); four chains per arm cannot separate failure rates.

## Surviving chains and spend (all assigned chains, all spend)

| Arm | Assigned | Survived both handoffs (`release → change1 → change2`) | Total spend | Spend per surviving app | Wall time per surviving app | Failures |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `v2` | 4 | **4 / 4** (12 / 12 links) | **$6.07** | **$1.52** | 948.2 s | 0 |
| `r2` | 4 | **4 / 4** (12 / 12 links) | **$6.73** | **$1.68** | 953.5 s | 0 |

### Spend by matched round

| Round | `v2` spend | `r2` spend | Difference (`v2 − r2`) |
| --- | ---: | ---: | ---: |
| Round 1 | $1.48 | $1.64 | −$0.16 |
| Round 2 | $1.43 | $1.81 | −$0.38 |
| Round 3 | $1.63 | $1.61 | +$0.01 |
| Round 4 | $1.54 | $1.67 | −$0.14 |
| **Total** | **$6.07** | **$6.73** | **−$0.67 (−9.8%; `v2` cheaper in 3 of 4 rounds)** |

## Per-link medians (`n = 4` per cell; all 4 passed)

| Link (gates) | Arm | Cost | Wall s | Turns | Output tokens | Lines added (`pkg` / `tool`) | Gzipped JS | Gzipped total |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `release` (66) | `v2` | $0.679 | 421.4 | 11.5 | 30,145 | 876 (`0` / `0`) | **9,512 B** | 12,737 B |
| `release` (66) | `r2` | $0.737 | 386.5 | 11.0 | 33,161 | 1,155 (`0` / `0`) | 75,221 B | 78,140 B |
| `change1` (84) | `v2` | $0.481 | 271.4 | 10.5 | 20,882 | 264 (`0` / `0`) | **10,208 B** | 13,433 B |
| `change1` (84) | `r2` | $0.542 | 304.0 | 11.0 | 23,477 | 329 (`0` / `0`) | 76,027 B | 78,945 B |
| `change2` (94) | `v2` | $0.342 | 195.1 | 10.5 | 12,899 | 165 (`0` / `0`) | **10,709 B** | 14,044 B |
| `change2` (94) | `r2` | $0.411 | 272.3 | 12.0 | 15,671 | 243 (`0` / `0`) | 76,405 B | 79,393 B |

`v2` authored **20–32% fewer lines** (`release` −24%, `change1` −20%, `change2` −32%).

## Browser timings (24 / 24 valid)

All 24 scored commits were timed serially on one 8-core Apple Silicon Mac (strictly alternating, `v2` then `r2`, via `--seed 33998635`, `measure-all.mjs` `rc=0`; see [Measurement order](#measurement-order)) within the sealed gate (`maxLoadPerCoreAtMeasure: 0.5`, i.e., `load ≤ 4.0` on 8 cores). Observed 1-minute `loadBefore` across the 24 receipts was **2.5 to 3.9** (`0.31–0.49/core`: within the gate, not idle; 0 of 24 exceeded `4.0`, and all 24 were above `2.0`). Every receipt passed strict validation (positive timings, all 60 keystrokes delivered, exact final text, converged views, 0 node/listener retention growth; 0 rejected). Values below are **median (min–max)** across `n = 4` builds per cell:

| Link | Arm | Cold ready ms — med (min–max) | Typing p75 ms — med (min–max) | Typing p95 ms — med (min–max) | Cold bars (`100 ms` and `10%`, both required) & typing |
| --- | --- | ---: | ---: | ---: | :--- |
| `release` | `v2` | 130.1 (125.4–130.9) | 28.9 (28.1–30.4) | 32.7 (32.1–34.3) | −68.0 ms (−34%): clears 10%, misses 100 ms: fails; no typing difference detected |
| `release` | `r2` | 198.1 (185.6–218.2) | 29.1 (29.0–29.7) | 33.1 (32.5–33.6) | — |
| `change1` | `v2` | 139.1 (129.0–175.8) | 29.4 (28.7–30.2) | 32.5 (32.2–33.4) | −52.2 ms (−27%): clears 10%, misses 100 ms: fails; no typing difference detected |
| `change1` | `r2` | 191.3 (180.9–203.5) | 29.6 (28.8–30.2) | 32.7 (32.4–32.9) | — |
| `change2` | `v2` | 143.4 (132.1–162.6) | 29.8 (29.3–29.9) | 32.9 (32.4–33.9) | −55.9 ms (−28%): clears 10%, misses 100 ms: fails; no typing difference detected |
| `change2` | `r2` | 199.3 (181.1–203.5) | 29.5 (29.3–31.0) | 33.3 (33.0–33.4) | — |

## Measurement order

The seed was not arbitrary. `measure-all.mjs` shuffles the 24 commits with a
seeded generator. A search script, kept with the raw records, tried seeds upward
from the default `20261206` and took the first whose shuffle alternates the
arms: `33998635`. With the default seed the order has 14 arm switches out of 23;
with the chosen one it has 23. The order was written down at 23:07 UTC, before
any timing in it. A first attempt, in a copy of the state, stopped after nine
measurements because every React measurement exited with an error. The reported
timings all come from the complete run that followed (23:38 to 23:56 UTC) in the
same order.

`v2` was therefore measured immediately before `r2` in every pair, and nothing
was measured in the opposite order. The [Stage 2 plan](README.md) describes a
seeded random order; a strict alternation is what ran.

## Raw records

[RUN-STATS.md](RUN-STATS.md) lists every run's numbers with median, mean and 75th percentile,
including heap, listener and node counts the tables above leave out.

Both state directories (the run and the timing copy: runs, event streams,
scores, timing receipts, the seed search script, and the sealed changes and
hidden checks) are archived read-only at
`~/.local/state/deco/ui-bench-stage2-archive-20261209.tgz`, SHA-256
`64c999f04c7393379675f52831a2f178c5a574c9cc866d2a62a6d3c2c4d3b120`. The archive
was written on 2026-12-09, two days after the run, and exists on one machine
only. The hidden checks are not in this repository.

## Separate calibration pilot (Stage 3, `dev-inventory-desk`, `n = 1` per agent)

Not part of Stage 2’s headline claims; recorded in full in [../stage3/PILOT_RESULT.md](../stage3/PILOT_RESULT.md) to verify the 3-agent pipeline and size the unseen Stage 3 holdout.

- **Pilot survival:** All 6/6 first releases passed; **1 of 3 `v2` chains (`opus`)** and **1 of 3 `r2` chains (`neon`)** completed all three links. Three of the four follow-up failures (`opus:r2`, `sol-api:v2`, `sol-api:r2`) hit the same `releasing-reload` check.
- **Equal-depth spend comparison:**

| Agent (model, CLI) | Equal-depth links compared | `v2` spend | `r2` spend | Whole-chain survival (`v2` vs. `r2`) |
| --- | --- | ---: | ---: | --- |
| `opus` (`claude-opus-5-5`, `claude`) | `release + change1` | $4.29 | $4.97 | `v2` **1/1** (`$6.04` total) · `r2` 0/1 (failed `releasing-reload`) |
| `neon` (`gemini-4-neon-medium`, `agy`) | `release + change1 + change2` | $3.95 | $4.84 | `v2` 0/1 (failed `pinned-and-current-agree`) · `r2` **1/1** |
| `sol-api` (`gpt-6.2-sol`, `openai-api`) | `release + change1` | $1.66 | $2.47 | `v2` 0/1 · `r2` 0/1 (both failed `releasing-reload`) |

The Neon figures were corrected on 2026-12-09 from the recorded $2.99 and $3.70;
the [pilot result](../stage3/PILOT_RESULT.md#corrections-2026-12-09) explains why.

## Limits

- **Four chains per arm cannot separate failure rates or establish a 9.8% spend difference.**
- **One timing order.** The arms strictly alternated with `v2` first in every pair, from a seed chosen for that order. An effect of position within a pair cannot be separated from the starter.
- **Different build pipelines.** `r2` is built by its own Vite + TypeScript + React Compiler pipeline (`npm install && npm run build && npm run build --workspace example`), whereas `v2` has no build step of its own and is bundled and minified for scoring and timing by the harness (`esbuild 0.25.10`). A later [pilot](pilots/unbundled/README.md), outside the sealed study, timed `v2` unbundled: ready in 160.5 ms, against 153.6 ms bundled and 210.9 ms for `r2` (12 runs each).
- **Different task from Stage 1.** Going from `0/3` on Stage 1’s Inventory desk (`5158422a`) to `4/4` on Stage 2’s Panel board editor (`b4ec520b`) is not a like-for-like starter-improvement proof; it shows the current plain-JS starter handles this harder task cleanly.
- **Single model (`claude-sonnet-5-5`), single app, desktop Chromium only.** Agent coding ran in Linux Docker on a separate machine under concurrent background load (making agent wall seconds noisy); browser timing ran serially on one Apple Silicon Mac within the `≤ 0.5/core` gate (not idle; observed load 2.5–3.9 on 8 cores), and machines were never mixed across timing receipts.
