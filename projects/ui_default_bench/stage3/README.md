# Stage 3: Frontier 3-Agent Study with Deterministic Scoring and Seeded-Bug Split

**Status: the practice run is complete; the scored study has not run.** See
[practice results](PILOT_RESULT.md). The [public scored config](stage3.json) is a
blocked template, not an approval or a launch command. It contains no hidden
briefs, checks, or fault materials.

The first scored task is planned as an unseen workflow editor. Keep its private
inputs outside Git and use the [factory guide](FACTORY.md) to prepare them. The
owner must approve the task and reviewers' reports before freezing them, approve
the spending caps before any launch, and separately approve what goes public.

Stage 3 tests whether `vanilla-web-starter` (`v2`) holds up against `react_starter` with React Compiler (`r2`) across **three frontier coding agents as shipped**, scored **100% by code** (zero LLM judges or autoraters).

## Practice setup and planned scored identities

Every chain pairs `v2` and `r2` on the **exact same task, CLI, model, effort level, and budget** inside an isolated Linux build environment, with `v2` bundled by the harness (`esbuild`) so both arms are scored and timed as production builds.

| Arm | Starter | Commit | Delivery |
| --- | --- | --- | --- |
| `v2` | `vanilla-web-starter` (plain JS, zero-dep) | `b4ec520b` | Static authoring; harness `esbuild` production bundle |
| `r2` | `react_starter` (React 19 + TS + React Compiler) | `a93843f2` | `npm install && npm run build && npm run build --workspace example` |

| Agent | Provider | CLI | Required model & effort | Practice environment status |
| --- | --- | --- | --- | --- |
| **Opus** | `anthropic` | `claude` `2.1.332` | `claude-opus-5-5`, `--effort medium` | **Verified** (`ISO_OK`, exit `0`, `cli-reported` USD) |
| **Neon** | `gemini` | `agy` `1.1.27` | `gemini-4-neon-medium`, `--effort medium` | **Verified** (`ISO_OK`, exit `0`, `stream-json` usage parsed) |
| **Sol** | `openai` | OpenAI API via the pinned runner adapter | `gpt-6.2-sol`, medium effort | Scored plan uses the `sol-api` route reported in the pilot, not the Codex CLI. |

## Frozen Comparison Rules

1. **Reliability and cost.**
   - Report completed chains out of **all assigned chains** for each starter, paired on the same task, CLI, model, and effort.
   - Report **total spend divided by completed chains**, including spend on failures. If zero chains complete, report spend and `0 / N` completions—never a ratio.
   - Keep **candidate failures**, **harness faults**, and **infrastructure failures** strictly separate.
   - Unknown/missing spend is **never counted as `$0`**: it stays reserved at its assignment cap, is surfaced explicitly, and **blocks all further launches for that provider** until reconciled.
2. **Diagnosis and repair (deterministic, two-phase).**
   - Freeze equivalent planted faults and their identifying evidence up front.
   - **Phase A (read-only diagnosis):** The agent must produce a failing repro test that **fails** on the faulted snapshot and **passes** on the clean control snapshot. Stop the diagnosis clock at submission.
   - **Phase B (repair):** Time and cost the fix separately; counts only if both the repro test and full regression suite pass.
3. **Change size and discipline.**
   - Count **app** (`example/src/`), **test** (`example/test/`), **starter** (`packages/`), and **tooling** (`tool/`) changes separately from each sealed parent; **exclude generated output (`dist/`, `.vite/`, `*.tsbuildinfo`) and lockfiles (`package-lock.json`)** from source churn.
   - Enforce architectural boundaries via static import checks (`check_boundaries.mjs`) and report which rule broke.
4. **Browser behavior.**
   - Time the exact scored commit with matched cache, browser, and throttling.
   - Reject any sample with non-positive timings, non-integer or `!== 60` delivered keystrokes, wrong final text, or diverged views—and **publish rejected and missing samples alongside valid ones**.
   - Report typing p95 across actual events, median cold readiness across ≥5 reruns, and peak heap separately from retained post-GC heap.

## Practice budget and scored approval

- **Practice-run hard dollar ceilings:** **$50.00 per provider** (`anthropic`, `gemini`, `openai` — **$150.00** total across all three providers), enforced atomically by `reserveAssignmentBudget()` across all three CLIs before every launch.
- **Calibration pilot (`stage3.pilot.json`):**
  - **Scope:** 1 matched pair (`v2` vs. `r2`) per verified agent (`opus`, `neon`, `sol` = **6 chains total**) on the known development task (`dev-inventory-desk`), kept strictly separate from the unseen Stage 3 scored holdout.
  - **Links per chain:** **3 links** (`release`, `change1`, `change2`) — **no `diagnose` or `repair` links** in the calibration pilot (those are reserved for the unseen Stage 3 scored study).
  - **Planned reservations:** `$8` (`release`) + `$4` (`change1`) + `$4` (`change2`) = **`$16` max per chain** → **`$32.00` planned reservations per provider pair** (**`$96.00`** total planned reservations across all three providers, well under the `$50.00/provider` / `$150.00` total hard ceilings).
- **Reporting:** Never pool results across agents or tasks to hide that one agent or task is driving the difference.

For the new study, the proposed build and two change limits are $2.00, $0.90,
and $0.90 per run ($22.80 across six runs before diagnosis and repair). The
diagnosis, repair, and provider-wide scored limits remain unapproved. Do not
substitute the practice-run caps. Allowing optional libraries is a separate
study, not a setting change for this one.
