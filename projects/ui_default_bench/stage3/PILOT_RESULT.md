# Stage 3 calibration pilot result (`dev-inventory-desk`)

Run 2026-12-07 on a Linux build host from [stage3.pilot.json](stage3.pilot.json) (known development task, kept strictly separate from the unseen Stage 3 scored holdout).
Three frontier agents paired `v2` (`vanilla-web-starter` `b4ec520b`) vs. `r2` (`react_starter` `a93843f2` + React Compiler), 3 links per chain (`release → change1 → change2`), zero LLM judges.

- **Total metered spend:** **$23.93** (`$11.01` Anthropic, `$8.78` Gemini, `$4.13` OpenAI — under the **$50.00/provider** hard cap, **$0 unreconciled**). The Gemini figure is corrected: the run recorded `$6.70`, and `$21.84` in total. See [Corrections](#corrections-2026-12-09).
- **Starter/tooling discipline:** `0` lines added in `packages/` and `0` lines added in `tool/` across all **15 scored links**. The import-boundary check gave no result for the React arm in this run (see Corrections).
- **Codex CLI note:** `sol` (`codex` on ChatGPT auth) hit ChatGPT’s usage limit on Turn 1 (`$0.00`, reconciled as `reconciled-quota-refusal-0-tokens` and excluded from `sol-api`). `sol-api` ran `gpt-6.2-sol` (`medium`) directly via OpenAI `/v1/responses` (`cli: "openai-api"`, burning the OpenAI API credit) and is reported separately as its own agent harness.

## Per-agent, per-arm summary (never pooled; equal-depth spend shown separately)

| Agent (model, CLI) | Arm | Completed chains | Equal-depth spend (`v2` vs. `r2`) | Total chain spend | Cost / completed | Where chain broke (failing gate) |
| :--- | --- | ---: | ---: | ---: | ---: | :--- |
| **`opus`** (`claude-opus-5-5`, `claude`) | **`v2`** | **1 / 1** | $4.29 (`release+change1`) | $6.04 | $6.04 | — (68/68 passed) |
| **`opus`** (`claude-opus-5-5`, `claude`) | **`r2`** | 0 / 1 | $4.97 (`release+change1`) | $4.97 | — | `change1` 57/58 (`releasing-reload`) |
| **`neon`** (`gemini-4-neon-medium`, `agy`) | **`v2`** | 0 / 1 | $3.95 (`all 3 links`) | $3.95 | — | `change2` 67/68 (`pinned-and-current-agree`) |
| **`neon`** (`gemini-4-neon-medium`, `agy`) | **`r2`** | **1 / 1** | $4.84 (`all 3 links`) | $4.84 | $4.84 | — (68/68 passed) |

Neon costs here and below are the corrected values.
| **`sol-api`** (`gpt-6.2-sol`, `openai-api`) | **`v2`** | 0 / 1 | $1.66 (`release+change1`) | $1.66 | — | `change1` 57/58 (`releasing-reload`) |
| **`sol-api`** (`gpt-6.2-sol`, `openai-api`) | **`r2`** | 0 / 1 | $2.47 (`release+change1`) | $2.47 | — | `change1` 57/58 (`releasing-reload`) |

## Per-link receipts

| Agent | Arm | Link | Result | Gates | Cost | Wall s | App LOC added | Test LOC added | Gzipped JS (Total) |
| :--- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `opus` | `v2` | `release` | PASS | 44/44 | **$2.90** | 637.0 | 1,211 | 557 | **11.6 KB** (14.8 KB) |
| `opus` | `r2` | `release` | PASS | 44/44 | $3.45 | 717.5 | 1,457 | 822 | 76.3 KB (79.3 KB) |
| `opus` | `v2` | `change1` | PASS | 58/58 | **$1.39** | 521.5 | 255 | 264 | **12.4 KB** (15.7 KB) |
| `opus` | `r2` | `change1` | FAIL | 57/58 | $1.52 | 354.7 | 376 | 410 | 77.2 KB (80.2 KB) |
| `opus` | `v2` | `change2` | PASS | 68/68 | $1.75 | 682.4 | 240 | 403 | **12.9 KB** (16.3 KB) |
| `neon` | `v2` | `release` | PASS | 44/44 | **$1.76** | 659.2 | 1,343 | 539 | **10.8 KB** (14.3 KB) |
| `neon` | `r2` | `release` | PASS | 44/44 | $2.06 | 642.5 | 1,730 | 619 | 76.5 KB (79.8 KB) |
| `neon` | `v2` | `change1` | PASS | 58/58 | **$1.11** | 485.6 | 343 | 349 | **11.5 KB** (15.0 KB) |
| `neon` | `r2` | `change1` | PASS | 58/58 | $1.39 | 514.4 | 424 | 440 | 77.6 KB (80.9 KB) |
| `neon` | `v2` | `change2` | FAIL | 67/68 | **$1.07** | 517.5 | 369 | 309 | **12.3 KB** (15.9 KB) |
| `neon` | `r2` | `change2` | PASS | 68/68 | $1.38 | 504.0 | 457 | 365 | 78.3 KB (81.6 KB) |
| `sol-api` | `v2` | `release` | PASS | 44/44 | **$0.98** | 351.9 | 619 | 319 | **10.2 KB** (14.4 KB) |
| `sol-api` | `r2` | `release` | PASS | 44/44 | $1.46 | 519.0 | 1,871 | 418 | 76.9 KB (82.4 KB) |
| `sol-api` | `v2` | `change1` | FAIL | 57/58 | **$0.68** | 315.2 | 142 | 216 | **10.6 KB** (14.9 KB) |
| `sol-api` | `r2` | `change1` | FAIL | 57/58 | $1.01 | 330.9 | 287 | 296 | 77.6 KB (83.1 KB) |

## What this pilot tells us for sizing the unseen Stage 3 holdout

1. **First-release parity across all three frontier agents:** `6 / 6` first releases passed `44 / 44` (`v2` 3/3, `r2` 3/3)—including on the exact Inventory desk task where the old day-one `V2` (`5158422a`) went `0 / 3` in Stage 1.
2. **Consistent cost & app-source advantage for `v2` across all 7 matched link pairs:** On every link where both arms ran (`release` × 3, `change1` × 3, `change2` × 1), `v2` cost less (**8.7–33% less**) and wrote fewer `example/src/` lines (**17–67% fewer**) than `r2`.
3. **Failure modes are state-modeling bugs, not DOM-vs-React bugs:** Three of the four failures (`opus:r2`, `sol-api:v2`, `sol-api:r2`) were the exact same single gate (`releasing-reload`, 57/58), and the fourth (`neon:v2`, `pinned-and-current-agree`, 67/68) was also a single state-sync gate.
4. **Measured chain costs for sizing the unseen Stage 3 holdout** (adding 2-phase `diagnose` + `repair` links ≈ +$1.50–$3.50/chain):
   - **`opus`:** ~$6.00/chain (3 links) → ~$9.50/chain with diagnosis+repair → **3 pairs (6 chains) ≈ ~$57 expected** (hard cap ~$75–$90).
   - **`neon`:** ~$4.40/chain (3 links, corrected from ~$3.35) → ~$6.05/chain with diagnosis+repair → **3 pairs (6 chains) ≈ ~$36 expected** (hard cap ~$50).
   - **`sol-api`:** ~$2.05/chain (2 links; ~$3.00–$3.50 for 3 links) → ~$5.00/chain with diagnosis+repair → **3 pairs (6 chains) ≈ ~$30 expected** (hard cap ~$50).
5. **The step limits proposed for the scored study are below most of these steps.** The [proposed limits](README.md#practice-budget-and-scored-approval) are $2.00, $0.90 and $0.90. Here 11 of the 15 steps cost more than the limit for their step: all five Opus steps, five of six Neon steps and one of four Sol steps. This is a different task from the scored one; the limits are the owner's to set.

## Corrections (2026-12-09)

Found while checking the runner before the scored study. The receipts are unchanged.

1. **Gemini-route costs were recorded too low.** The runner treated the `agy` CLI's `input_tokens` as if it included cache reads and subtracted the cache reads from it. In all six Neon steps the cache reads were 9.0 to 19.3 times `input_tokens`, so the two counts are separate and the uncached input was priced at zero. Repricing the saved token counts with the same price table:

   | Arm | Link | Recorded | Corrected |
   | --- | --- | ---: | ---: |
   | `v2` | `release` | $1.38 | $1.76 |
   | `v2` | `change1` | $0.83 | $1.11 |
   | `v2` | `change2` | $0.79 | $1.07 |
   | `r2` | `release` | $1.63 | $2.06 |
   | `r2` | `change1` | $1.00 | $1.39 |
   | `r2` | `change2` | $1.07 | $1.38 |
   | Total | | $6.70 | $8.78 |

   `v2` still cost less than `r2` at each Neon step: 14.3%, 20.3% and 22.5% less (recorded: 15.5%, 17.8%, 26.0%). Not established: whether the CLI's `output_tokens` includes the thinking tokens it reports separately. If it does not, and they are billed at the output price, the six steps cost up to $1.66 more in total.
2. **The cost range in finding 2 was wrong.** It read "15–33% less". The smallest difference is Opus `change1` at 8.7% ($1.39 against $1.52), on the recorded figures as well as the corrected ones.
3. **The import-boundary check gave no result for React.** In all 7 React steps the starter's checker stopped with `ERR_MODULE_NOT_FOUND`, because the runner called it before the app's packages were installed. In all 8 vanilla steps it ran and passed. At the runner revision that produced these receipts the boundary result was not part of the pass decision, so no verdict changes. The runner now takes the checker from the pinned starter commit and runs it after the build.
4. **The run did not use the sealed runner throughout.** [SEALED.pilot.json](SEALED.pilot.json) matches Gamma commit `b4c3da3c7` (sealed 21:00 UTC). Two later commits, `63bf6c959` (23:21 UTC) and `9afcd5169` (23:29 UTC), changed three of its five files (`stage3.pilot.json`, `runner/adapters.mjs`, `runner/run.mjs`) while the run was under way (receipts span 23:06 to 00:25 UTC). The files on the build host match `9afcd5169`, and no new seal was written. The seal is kept as the record of what was planned. The runner now refuses to run a practice config whose sealed files have changed, so this config needs a new freeze before any rerun.
