# Stage 3: Frontier 3-Agent Study with Deterministic Scoring and Seeded-Bug Split

**Status: the practice run is complete; the scored study has not run.** See
[practice results](PILOT_RESULT.doc.jsonl). The scored study is two separate plans, each
with a public config that is a blocked template, not an approval or a launch
command: [build, change, change](stage3.json) and
[diagnose, repair](stage3.repair.json). Neither contains hidden briefs, checks,
inherited apps or fault materials.

The two plans are not chained. A planted fault cannot be matched across apps
that each agent wrote differently, so diagnosis and repair run on one fixed app
per starter that the agent did not write.

The first scored task is planned as an unseen workflow editor. Keep its private
inputs outside Git and use the [factory guide](FACTORY.doc.jsonl) to prepare them. The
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

The practice run used starter commits `b4ec520b` and `a93843f2`. Both starters'
histories were rewritten on 2026-12-10. The scored configs pin the rewritten
commits `39c87ed8` and `6abc7ae5`, which hold the same files (tree ids
`3cf5ea7c` and `b7d5deb9`, compared from clean clones on the build host).

The environment checks above date from the practice run (2026-12-07). The
sandbox changed on 2026-12-09: builders now run on a separate container network,
and the Claude CLI sees a private config directory holding only the login. The
runner refuses probe receipts made before that change, so each route must pass a
new probe on the run host before any launch.

## Frozen Comparison Rules

1. **Reliability and cost.**
   - Report completed chains out of **all assigned chains** for each starter, paired on the same task, CLI, model, and effort.
   - Report **total spend divided by completed chains**, including spend on failures. If zero chains complete, report spend and `0 / N` completions—never a ratio.
   - Keep **candidate failures**, **harness faults**, and **infrastructure failures** strictly separate.
   - Unknown/missing spend is **never counted as `$0`**: it stays reserved at its assignment cap, is surfaced explicitly, and **blocks all further launches for that provider** until reconciled.
   - Every route stops at its step cap **during the call**, not only before the next launch. A stopped step is recorded as `budget-stopped` and scored as it stands.
2. **Diagnosis and repair (deterministic, two-phase, its own plan).**
   - Each arm inherits one fixed app, built on its starter by the check author and passing every check. The same app-level fault is planted in both. The agent gets the faulted app and the symptom, never the clean app or the diff.
   - The fault patch also removes the app's own tests of the faulted behavior, and the faulted app must still pass its own test suite, so the tests do not point at the fault.
   - Report diagnosis and repair apart from build and change survival. They are different apps and different agents' code.
   - Freeze equivalent planted faults and their identifying evidence up front.
   - **Phase A (read-only diagnosis):** The agent must produce a failing repro test that **fails** on the faulted snapshot and **passes** on the clean control snapshot. Stop the diagnosis clock at submission.
   - **Phase B (repair):** Time and cost the fix separately; counts only if both the repro test and full regression suite pass.
3. **Change size and discipline.**
   - Count **app** (`example/src/`), **test** (`example/test/`), **starter** (`packages/`), and **tooling** (`tool/`) changes separately from each sealed parent; **exclude generated output (`dist/`, `.vite/`, `*.tsbuildinfo`) and lockfiles (`package-lock.json`)** from source churn.
   - Enforce architectural boundaries via static import checks (`check_boundaries.mjs`) and report which rule broke. The runner uses the checker and policy from the pinned starter commit, not the submission's copy, and runs them after the build.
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

### Proposed limits for the scored study (not approved)

Each plan runs three pairs per agent: 3 agents, 2 starters, 3 repetitions, so 18
chains per plan. The public templates carry no caps. These are the proposals:

| Plan | Step ceilings | Ceiling per chain | Ceiling for 18 chains |
| --- | --- | ---: | ---: |
| Build, change, change | $6, $3, $3 | $12 | $216 |
| Diagnose, repair | $2, $3 | $5 | $90 |
| Both | | $17 | $306 |

Proposed provider caps across both plans are $90 (Anthropic), $50 (Gemini) and
$50 (OpenAI), $190 in all. **That is less than the $306 the step ceilings add up
to.** A provider cap can therefore stop a provider's remaining assignments before
all 18 chains finish. Stopped and unstarted assignments are reported as such and
are never counted as failures of a starter.

Expected spend, from practice-run chain costs, is about $82 for the build plan.
No diagnosis or repair step has ever run, so the roughly $41 expected for the
repair plan is an estimate, not a measurement.

The earlier proposal of $2.00, $0.90 and $0.90 is withdrawn: in the practice run,
11 of the 15 steps cost more than that ([per-step costs](PILOT_RESULT.doc.jsonl#per-link-receipts)).
The step ceilings above sit above every practice step. A step that reaches its
ceiling is ended and scored as it stands. The practice task is not the scored
task. Do not substitute the practice-run caps. The limits are the owner's to
set, and nothing here approves spending. Allowing optional libraries is a
separate study, not a setting change for this one.

## Before the scored freeze

The freeze refuses until the checks have been seen working. It builds each
untouched starter and requires it to pass its own boundary check and fail the
release checks. It requires two reference apps to pass at every step and a planted
fault to fail at every step. For the repair plan it builds each inherited app
both clean and faulted: clean, it must pass its boundary check, every check and
the reference reproduction; faulted, it must fail the check the fault was planted
for and the reference reproduction on that assertion. The [factory guide](FACTORY.doc.jsonl#controls-the-freeze-runs) gives
the config shape and the command that runs these controls alone, without an
agent or any spend.

Published figures come from code: the `report` phase writes the tables from the
audited scorecard, and the `publication` phase refuses a table that differs.
