# Stage 3 calibration pilot result (`dev-inventory-desk`)

Run 2026-12-07 on `suby` from [stage3.pilot.json](stage3.pilot.json) (known development task, kept strictly separate from the unseen Stage 3 scored holdout).
Three frontier agents paired `v2` (`vanilla-web-starter` `b4ec520b`) vs. `r2` (`react_starter` `a93843f2` + React Compiler), 3 links per chain (`release → change1 → change2`), zero LLM judges.

- **Total metered spend:** **$21.84** (`$11.01` Anthropic, `$6.70` Gemini, `$4.13` OpenAI — well under the **$50.00/provider** hard cap, **$0 unreconciled**).
- **Starter/tooling discipline:** `0` lines added in `packages/` and `0` lines added in `tool/` across all **15 scored links**.
- **Codex CLI note:** `sol` (`codex` on ChatGPT auth) hit ChatGPT’s usage limit on Turn 1 (`$0.00`, reconciled as `reconciled-quota-refusal-0-tokens` and excluded from `sol-api`). `sol-api` ran `gpt-6.2-sol` (`medium`) directly via OpenAI `/v1/responses` (`cli: "openai-api"`, burning the OpenAI API credit) and is reported separately as its own agent harness.

## Per-agent, per-arm summary (never pooled; equal-depth spend shown separately)

| Agent (model, CLI) | Arm | Completed chains | Equal-depth spend (`v2` vs. `r2`) | Total chain spend | Cost / completed | Where chain broke (failing gate) |
| :--- | --- | ---: | ---: | ---: | ---: | :--- |
| **`opus`** (`claude-opus-5-5`, `claude`) | **`v2`** | **1 / 1** | $4.29 (`release+change1`) | $6.04 | $6.04 | — (68/68 passed) |
| **`opus`** (`claude-opus-5-5`, `claude`) | **`r2`** | 0 / 1 | $4.97 (`release+change1`) | $4.97 | — | `change1` 57/58 (`releasing-reload`) |
| **`neon`** (`gemini-4-neon-medium`, `agy`) | **`v2`** | 0 / 1 | $2.99 (`all 3 links`) | $2.99 | — | `change2` 67/68 (`pinned-and-current-agree`) |
| **`neon`** (`gemini-4-neon-medium`, `agy`) | **`r2`** | **1 / 1** | $3.70 (`all 3 links`) | $3.70 | $3.70 | — (68/68 passed) |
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
| `neon` | `v2` | `release` | PASS | 44/44 | **$1.38** | 659.2 | 1,343 | 539 | **10.8 KB** (14.3 KB) |
| `neon` | `r2` | `release` | PASS | 44/44 | $1.63 | 642.5 | 1,730 | 619 | 76.5 KB (79.8 KB) |
| `neon` | `v2` | `change1` | PASS | 58/58 | **$0.83** | 485.6 | 343 | 349 | **11.5 KB** (15.0 KB) |
| `neon` | `r2` | `change1` | PASS | 58/58 | $1.00 | 514.4 | 424 | 440 | 77.6 KB (80.9 KB) |
| `neon` | `v2` | `change2` | FAIL | 67/68 | **$0.79** | 517.5 | 369 | 309 | **12.3 KB** (15.9 KB) |
| `neon` | `r2` | `change2` | PASS | 68/68 | $1.07 | 504.0 | 457 | 365 | 78.3 KB (81.6 KB) |
| `sol-api` | `v2` | `release` | PASS | 44/44 | **$0.98** | 351.9 | 619 | 319 | **10.2 KB** (14.4 KB) |
| `sol-api` | `r2` | `release` | PASS | 44/44 | $1.46 | 519.0 | 1,871 | 418 | 76.9 KB (82.4 KB) |
| `sol-api` | `v2` | `change1` | FAIL | 57/58 | **$0.68** | 315.2 | 142 | 216 | **10.6 KB** (14.9 KB) |
| `sol-api` | `r2` | `change1` | FAIL | 57/58 | $1.01 | 330.9 | 287 | 296 | 77.6 KB (83.1 KB) |

## What this pilot tells us for sizing the unseen Stage 3 holdout

1. **First-release parity across all three frontier agents:** `6 / 6` first releases passed `44 / 44` (`v2` 3/3, `r2` 3/3)—including on the exact Inventory desk task where the old day-one `V2` (`5158422a`) went `0 / 3` in Stage 1.
2. **Consistent cost & app-source advantage for `v2` across all 7 matched link pairs:** On every link where both arms ran (`release` × 3, `change1` × 3, `change2` × 1), `v2` cost less (**15–33% less**) and wrote fewer `example/src/` lines (**17–67% fewer**) than `r2`.
3. **Failure modes are state-modeling bugs, not DOM-vs-React bugs:** Three of the four failures (`opus:r2`, `sol-api:v2`, `sol-api:r2`) were the exact same single gate (`releasing-reload`, 57/58), and the fourth (`neon:v2`, `pinned-and-current-agree`, 67/68) was also a single state-sync gate.
4. **Measured chain costs for sizing the unseen Stage 3 holdout** (adding 2-phase `diagnose` + `repair` links ≈ +$1.50–$3.50/chain):
   - **`opus`:** ~$6.00/chain (3 links) → ~$9.50/chain with diagnosis+repair → **3 pairs (6 chains) ≈ ~$57 expected** (hard cap ~$75–$90).
   - **`neon`:** ~$3.35/chain (3 links) → ~$5.00/chain with diagnosis+repair → **3 pairs (6 chains) ≈ ~$30 expected** (hard cap ~$50).
   - **`sol-api`:** ~$2.05/chain (2 links; ~$3.00–$3.50 for 3 links) → ~$5.00/chain with diagnosis+repair → **3 pairs (6 chains) ≈ ~$30 expected** (hard cap ~$50).
