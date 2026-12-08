# Stage 2 result: Panel board editor, plain-JS vanilla vs. React + Compiler

Run 2026-12-07 from the sealed freeze at Gamma commit `dcc6a0550` ([SEALED.json](SEALED.json)).
Model `claude-sonnet-5-5`. Eight chains (four per arm), 24 links total.
Metered spend **$12.80** of the $30.40 cap. Zero timeouts, zero harness faults, zero edits to `packages/` or `tool/` in any link.

## Arms

| Arm | Starter | Commit | Delivery |
| --- | --- | --- | --- |
| `v2` | `vanilla-web-starter` (plain JS, zero dependencies, no build) | `b4ec520b` | Harness `esbuild 0.25.10` production bundle |
| `r2` | `react_starter` (React 19 + TypeScript + React Compiler) | `a93843f2` | `npm install && npm run build && npm run build --workspace example` |

## Headline: surviving chains and cost (all assigned chains, all spend)

| Arm | Assigned | Survived both handoffs (`release → change1 → change2`) | Total spend | Cost per surviving app | Wall time per surviving app | Failures |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `v2` | 4 | **4 / 4** (12 / 12 links) | **$6.07** | **$1.52** | 948.2 s | 0 |
| `r2` | 4 | **4 / 4** (12 / 12 links) | **$6.73** | **$1.68** | 953.5 s | 0 |

### Matched rounds (paired by round on `suby`)

| Round | `v2` total spend | `r2` total spend | Cheaper arm |
| --- | ---: | ---: | --- |
| Round 1 | **$1.48** | $1.64 | `v2` (−$0.16) |
| Round 2 | **$1.43** | $1.81 | `v2` (−$0.38) |
| Round 3 | $1.63 | **$1.61** | `r2` (−$0.01) |
| Round 4 | **$1.54** | $1.67 | `v2` (−$0.14) |
| **Total** | **$6.07** | **$6.73** | **`v2` in 3 of 4 rounds (−9.8% overall)** |

## Per-link medians (`n = 4` per cell; all 4 passed)

| Link (gates) | Arm | Cost | Wall s | Turns | Output tokens | Lines added (`pkg` / `tool`) | Gzipped JS | Gzipped total |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `release` (66) | `v2` | **$0.679** | 421.4 | 11.5 | 30,145 | 876 (`0` / `0`) | **9,512 B** | 12,737 B |
| `release` (66) | `r2` | $0.737 | 386.5 | 11.0 | 33,161 | 1,155 (`0` / `0`) | 75,221 B | 78,140 B |
| `change1` (84) | `v2` | **$0.481** | 271.4 | 10.5 | 20,882 | 264 (`0` / `0`) | **10,208 B** | 13,433 B |
| `change1` (84) | `r2` | $0.542 | 304.0 | 11.0 | 23,477 | 329 (`0` / `0`) | 76,027 B | 78,945 B |
| `change2` (94) | `v2` | **$0.342** | 195.1 | 10.5 | 12,899 | 165 (`0` / `0`) | **10,709 B** | 14,044 B |
| `change2` (94) | `r2` | $0.411 | 272.3 | 12.0 | 15,671 | 243 (`0` / `0`) | 76,405 B | 79,393 B |

- Across links, `v2` authored **20–32% fewer lines** (`release` −24%, `change1` −20%, `change2` −32%).
- At the final handoff (`change2`), `v2` shipped **7.1× smaller gzipped JS** (10.7 KB vs. 76.4 KB; −86%) and **5.7× smaller total gzip** (14.0 KB vs. 79.4 KB).

## Serial browser timings (`mars`, 24 / 24 valid, 0 failed, 0 missing)

All 24 scored commits were timed serially on one quiet machine (`mars`, macOS Apple Silicon, 8 cores, `load ≤ 0.5/core`, interleaved order via `--seed 33998635`, `measure-all.mjs` `rc=0`). Every receipt passed strict validation (positive timings, all 60 keystrokes delivered, exact final text, converged views; 0 rejected).

| Link (`n = 4`/arm) | `v2` cold ready (med) | `r2` cold ready (med) | Cold delta | `v2` typing p75 / p95 | `r2` typing p75 / p95 |
| --- | ---: | ---: | ---: | ---: | ---: |
| `release` | **130.1 ms** | 198.1 ms | **−68.0 ms (−34%)** | 28.9 / 32.7 ms | 29.1 / 33.1 ms |
| `change1` | **139.1 ms** | 191.3 ms | **−52.2 ms (−27%)** | 29.4 / 32.5 ms | 29.6 / 32.7 ms |
| `change2` | **143.4 ms** | 199.3 ms | **−55.9 ms (−28%)** | 29.8 / 32.9 ms | 29.5 / 33.3 ms |

- **Cold readiness:** `v2` was **52–68 ms (27–34%) faster** at every link—clearing the 10% relative threshold but below the 100 ms absolute threshold.
- **Typing under 4× CPU throttle:** Tied (~29 ms p75, ~33 ms p95 for both arms).

## Limits

- **Four chains per arm cannot separate failure rates.** `4/4` vs. `4/4` shows both arms passed this sample, not equal long-run reliability.
- **Cost difference is observed, not statistically established.** `v2` was cheaper in 3 of 4 matched rounds ($6.07 vs. $6.73).
- **Different task from Stage 1.** Moving from `0/3` on Stage 1’s Inventory desk (`5158422a`) to `4/4` on Stage 2’s Panel board editor (`b4ec520b`) is not a like-for-like starter-improvement proof; it shows the current plain-JS starter handles this harder task cleanly.
- **Single model (`claude-sonnet-5-5`), single app, desktop Chromium only.** Agent coding ran in Linux Docker on `suby` under concurrent background load (making agent wall seconds noisy); browser timing ran serially on quiet macOS `mars` (never mixed across machines).
