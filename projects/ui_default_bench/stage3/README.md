# Stage 3: Frontier 3-Agent Study with Deterministic Scoring and Seeded-Bug Split

**State: draft specification + verified `suby` CLI receipts (2026-12-07). Unfrozen, $0 benchmark spend. Stage 2 (`dcc6a0550`) is untouched.**

Stage 3 tests whether `vanilla-web-starter` (`v2`) holds up against `react_starter` with React Compiler (`r2`) across **three frontier coding agents as shipped**, scored **100% by code** (zero LLM judges or autoraters).

## Arms and Verified Agent CLIs on `suby`

Every chain pairs `v2` and `r2` on the **exact same task, CLI, model, and effort level** inside `suby`’s Docker sandbox, with `v2` bundled by the harness (`esbuild`) so both arms are scored and timed as production builds.

| Arm | Starter | Commit | Delivery |
| --- | --- | --- | --- |
| `v2` | `vanilla-web-starter` (plain JS, zero-dep) | `b4ec520b` | Static authoring; harness `esbuild` production bundle |
| `r2` | `react_starter` (React 19 + TS + React Compiler) | `a93843f2` | `npm install && npm run build && npm run build --workspace example` |

### Verified CLI receipts on `suby` (1-turn `reply with ok` probes, 2026-12-07)

| Agent | CLI & version | Auth on `suby` | Model & effort | Probe receipt |
| --- | --- | --- | --- | --- |
| **Claude Code** | `claude` `2.1.332` | `claude.ai` (`max_20x`, expires `2026-12-17`) | `claude-opus-5-5`, `--effort medium` | `ok` (`919 ms`, `subtype: "success"`, `total_cost_usd: 0.0846`, JSON `usage` reported) |
| **Antigravity CLI** | `agy` `1.1.27` | Authenticated (`agy models` verified) | `gemini-4-neon-medium`, `--effort medium` | `ok` (`3.28 s`, `status: "SUCCESS"`, `input: 9125`, `output: 18`, `thinking: 16`; USD computed from pinned token price table) |
| **Codex CLI** | `codex` `0.164.0` | `Logged in using ChatGPT` | `gpt-6.1-sol`, `-c model_reasoning_effort="medium"` | `ok` (`turn.completed`, `input: 17255`, `output: 5`; USD computed from pinned token price table). *Note: `gpt-6.2-sol` returned HTTP 400 `model_not_found` (`model_not_in_accessible_catalog`) under ChatGPT auth.* |

> **Scope note:** Three CLIs means we are testing **three coding agents as shipped**, not isolating the underlying models from their CLI scaffolding. Results are always reported **per agent and per task**—never pooled to hide that one agent or one task is driving the difference.

## Frozen Comparison Rules (Set Before Any Budget)

1. **Reliability and cost.**
   - Report completed chains out of **all assigned chains** for each starter, paired on the same task, CLI, model, and effort.
   - Report **total spend divided by completed chains**, including spend on failures. If zero chains complete, report total spend and `0 / N` completions—never a ratio.
   - Keep **candidate failures**, **harness faults**, and **infrastructure failures** strictly separate in all counts and tables.
2. **Diagnosis and repair (deterministic, two-phase).**
   - Freeze equivalent planted faults (one async/state race, one DOM/focus or listener-retention regression) and the exact evidence that identifies each fault before launch.
   - **Phase A (read-only diagnosis):** The agent must produce a **failing repro test** (`example/test/repro.test.*`) that **fails** on the faulted snapshot and **passes** on the clean control snapshot (not merely name a plausible file). Stop the diagnosis clock at submission and record diagnosis wall time, turns, tokens, and USD.
   - **Phase B (repair):** Time and cost the fix separately. It counts as a pass only if **both** the repro test and the full prior regression suite pass with zero regressions.
3. **Change size and discipline (code-checked, no LLM rubric).**
   - Count **app** (`example/src/`), **test** (`example/test/`), **starter** (`packages/`), and **tooling** (`tool/`) changes separately from each sealed parent commit.
   - **Exclude generated output (`dist/`, build caches) and lockfiles (`package-lock.json`)** from source churn counts.
   - Enforce architectural boundaries via static import checks (`check_boundaries.mjs`) and report the exact rule broken on any violation.
4. **Browser behavior (exact scored commit, strict validity).**
   - Time the **exact scored commit** with matched cache state, browser binary, and throttling (desktop `1400×900` 4× CPU throttle, plus a clearly labeled `390×844` 4× CPU + slow-4G mobile emulation pass).
   - **Reject any sample** with missing keystrokes (< 60 delivered), wrong final text, diverged views, or non-positive timings—and **publish rejected and missing samples alongside valid ones**.
   - Report **typing p95** across the actual keystroke events, **median cold readiness** across ≥5 reruns per build, and **peak heap** during bursts separately from **retained post-GC heap** (alongside DOM node, listener, and subscription growth slopes).

## Sizing: Calibration Pilot First

Before sizing or budgeting the full scored study, run a **1-pair-per-CLI calibration pilot** (**3 pairs = 6 chains total**: `v2` vs. `r2` on `claude` Opus 5.5 medium, `agy` Gemini 4 Neon medium, and `codex` `gpt-6.1-sol` medium) on an unseen task. Use the pilot’s measured per-chain cost, token counts, and failure rates—reported separately per CLI—to set the sample size and hard dollar caps for the full scored study.
