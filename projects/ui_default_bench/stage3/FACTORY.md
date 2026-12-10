# Stage 3 workflow

The public repo contains the runner, a blocked [config template](stage3.json),
and process documents. Put the unseen task and all answer keys outside the Git
checkout. Do not adapt anything in the starter repos or the frozen practice run
to a scored task.

## Prepare the private task

1. A task author drafts the initial workflow, deterministic service simulator,
   and two changes. Give that brief to a separate check author, without the
   starters or any submissions. The check author writes the checks, records
   ambiguous requirements, and proves that two differently structured
   reference apps pass and that planted behavior faults fail the intended
   checks. The check author hands over those apps as the
   [controls](#controls-the-freeze-runs) the freeze runs. No scored run starts
   with these checks unvalidated.
   For the repair plan the check author also builds one finished app on each
   pinned starter, changing nothing under `packages/` or `tool/` and leaving the
   supplied service untouched, and plants the same app-level fault in both. Each
   fault patch removes the app's own tests of the faulted behavior, and the
   faulted app must still pass its own test suite.
2. Give the participant materials to separate reviewers. Ask one to make the
   case that the setup unfairly favors vanilla and the other to look for the
   opposite. Neither edits the tests. Save the two reports and any unresolved
   objections. Use [the role briefs](templates/roles.md) to hand off the work.
3. Prepare a directory owned by the operator, with access only for that user
   (mode 0700). Put the private config at `stage3.json`, task materials under
   `task/`, and reviewer reports at `review/react.md` and `review/vanilla.md`.
   Put run receipts under `state/`, not under the hashed task tree. Build
   assignments must not have that private directory in their working tree.
4. Pin the two starter commits, the tested Opus and Neon CLI versions, and
   Sol's API adapter digest, model, and effort. The third route is `sol-api`;
   do not silently substitute the Codex CLI when a quota or provider fails.
   Record the paired order, per-step caps, per-provider caps, and machine load
   rules. The blocked template cannot launch a paid assignment.
   - Each pinned starter commit must contain `tool/check_boundaries.mjs` and
     `tool/architecture.json`; the runner scores with those copies.
   - `adapterSha256` is the SHA-256 of `runner/openai_api_agent.mjs` at the
     runner revision being frozen. The adapter changed on 2026-12-09, so an
     older digest no longer matches.
   - Every route other than the Claude CLI needs a price table in the config.
     The runner meters those routes from it and refuses a config without one.
   - Each route needs a passing probe receipt under `state/probes/`, made on
     the run host with the sandbox code being frozen. Receipts made before a
     sandbox change are refused. A probe is one small paid call per route (cap
     $0.50) and needs the owner's agreement; a scored config cannot launch one.

## Controls the freeze runs

The checks have to be seen accepting finished work and rejecting unfinished or
broken work before anything is sealed. Declare the check author's apps in the
private config. Each control is a directory under `task/` with `index.html` at
its root, served as it is:

```json
"controls": [
  { "id": "ref-a-release", "path": "task/controls/ref-a", "query": "stage=release", "stage": "release", "expect": "pass" },
  { "id": "ref-b-release", "path": "task/controls/ref-b/release", "stage": "release", "expect": "pass" },
  { "id": "fault-1", "path": "task/controls/fault-1", "stage": "change1", "expect": "fail", "failedGates": ["<check it must fail>"] }
],
"diagnosis": { "faultsByArm": { "v2": {
  "patchPath": "...", "symptomPath": "...", "checkPath": "...", "assertionId": "...",
  "control": { "reproPath": "task/controls/v2-fault/REPRO.json", "cleanPath": "task/controls/v2-fault/clean", "faultedPath": "task/controls/v2-fault/faulted" }
} } }
```

That `diagnosis` shape belongs to a practice config that chains diagnosis after
an agent's own changes. A scored repair plan (`links` of `diagnose`, `repair`)
declares its inherited apps instead:

```json
"diagnosis": { "faultsByArm": { "v2": {
  "inheritedPath": "task/repair/inherited/v2", "patchPath": "task/repair/fault-v2.patch",
  "symptomPath": "task/repair/SYMPTOM.md", "checkPath": "task/checks/<app>/check.mjs",
  "assertionId": "...", "reproPath": "task/repair/REPRO.reference.json"
} } }
```

`inheritedPath` is a plain source tree. Each top-level entry in it replaces the
pinned starter's, so it normally holds `example/` alone.

`stage` is `release`, `change1` or `change2`. `query` is optional, for a
reference app that serves every step from one directory. The freeze refuses
unless all of these hold:

- Each untouched pinned starter builds under the harness, passes its own
  boundary check, and fails the release checks.
- At every step the study scores, two reference apps in different directories
  pass.
- At every step, at least one control fails. At release the untouched starters
  count. A failing control that lists `failedGates` must fail those checks, not
  only some other one.
- For each arm's fault, the reference reproduction passes on the clean app and
  fails on the faulted app for the declared assertion.
- In a repair plan, each inherited app builds under the harness clean and
  faulted. Clean, it passes its boundary check and every check. Faulted, it
  fails the check the fault was planted for.

A check that crashes, or returns an incomplete verdict, on a control is reported
as a fault of the check. The results are recorded in `SEALED.json`. To run the
controls alone, with no agent, no spend and nothing sealed:

```sh
STAGE3_STATE=/absolute/path/to/private-root/state \
  node stage3/runner/run.mjs controls --config /absolute/path/to/private-root/stage3.json
```

It prints every result and exits 2 with a list of problems when a rule fails.

## Three owner approvals

- **Task:** The owner reviews the brief, both changes, check validation and
  both review reports before the freeze. Approval applies only to the exact
  reviewed bundle.
- **Spending:** The owner approves the per-step and provider-wide caps
  separately. The practice-run dollar reservations do not authorize spending
  on this study. Stop on unknown spend instead of assuming it was zero.
- **Publication:** The owner approves the exact sanitized public materials after
  the audit. Approval to run is not approval to publish. The factory does not
  push a report or copy original receipts into a public repo.

From `projects/ui_default_bench/`, use the factory to read the pending digests and see which approval is missing:

```sh
bash stage3/runner/launch.sh inspect --root /absolute/path/to/private-root
```

After the owner authorizes the relevant step, the operator records the matching
digest as `{"digest":"<64-character hash>"}` in `approve-task.json` or
`approve-spend.json`. The `publication` phase checks the corresponding
`approve-publication.json`; it does not upload anything. Do not create an
approval on the owner's behalf without authorization. The phases are `freeze`, `run`, `measure`, `audit`
and `report`; explicit execution requires `--execute`. A change to the approved
inputs invalidates the approval. No approval or scored seal ships with the
public template. The digest files are the only approvals: a `launchApproved`
key in the config is refused, because nothing ever read it.

The `report` phase writes `publication/summary.json` and
`publication/tables.md` from the audited scorecard. The writer quotes figures
only from those two files. The `publication` phase refuses when either is
missing or differs from the audited scorecard, so a retyped or edited number
cannot be approved.

## Score without changing the test

- Build, change, and change again. Each fresh builder receives the last
  submitted source plus the currently released request. The scored runner starts
  a new Git history for that worktree after installing the current request or
  fault, so earlier commits are not part of the agent's checkout. Builders must not
  receive hidden tests, future requests, reviewers' notes, or another arm's
  checkouts. Check the exact submitted commit, not whatever is at HEAD.
- The boundary check is the runner's. It takes the checker and its policy from
  the pinned starter commit, writes them over whatever the submission has, and
  runs them after the build. A violation is the builder's failure. A checker
  that cannot run is a harness fault.
- Every route stops at its step cap during the call: the Claude CLI through its
  own budget flag, the OpenAI adapter between requests, and the runner for a CLI
  that reports usage as it goes, by ending the process. A stopped step is
  recorded as `budget-stopped` with the spend at the stop and is scored as it
  stands. A CLI that gives its total only at the end has no total after a stop:
  that step's spend is unknown, stays reserved at its cap, and blocks the
  provider until the operator reconciles it.
- Builders run in a container on its own network, so services listening on the
  host's loopback address are out of reach. The Claude CLI sees a private config
  directory that holds only the login; host settings, history, skills, project
  list and MCP servers are not mounted.
- Diagnosis earns credit only if the submitted reproduction passes against a
  clean control and fails on the broken snapshot for the expected behavior.
  A missing import, a timeout, or a broken test runner does not count. Use the
  same approved behavior fault on matched controls. A patch that will not apply
  is an infrastructure issue, not an agent failure. Repairs must pass both
  the verified reproduction and the full check suite. Keep diagnosis and repair
  times, spend, and pass rates separate from build/change survival.
- Time passing builds on one machine, serially, in a seeded interleaved order.
  Match browser settings, cache, throttle, and workload. Capture rejected and
  missing samples alongside valid ones; do not claim a win from fewer than
  the required repeats. The private checker or dedicated timing driver must
  return actual browser measurements and declare the environment; a correctness
  checker that cannot measure timing does not satisfy that gate.
- Recompute totals from receipts. Report all assigned runs, including stopped
  ones, and do not count infrastructure errors as a loss for a starter.
  Report paired cases by task and model rather than hiding a reversal in a
  pooled average. The [report template](templates/report.md) separates what
  measurements showed from reviewer judgment.

Do not use a live agent to prove the runner works. First run the local synthetic
tests: known-bad output must not become a pass, and an incidental diagnosis
failure must not reach the repair step. No provider requests are needed.

```sh
node --test stage3/runner/*.test.mjs
```

They take an untouched starter, a tampered boundary checker, a reproduction that
passes or fails on both snapshots, a repair that breaks an earlier change, a
changed seal and a run that reaches its spending cap through the real commands.

## Publication checklist

- Include task identity, starter and runner revisions, check coverage, pairing,
  exact byte units, timing conditions, and counts of failures and missing data.
- Scrub credentials, machine names, usernames, full paths, unrelated work,
  private source, and any real records from logs or example data. Inspect
  nested JSON, filenames, screenshots, and Git metadata as well as prose.
- Preserve sealed originals unchanged offline. Publish only the approved,
  sanitized subset. Link from the starter READMEs to Gamma instead of copying
  receipts into the starters.
- Do not publish a still-unseen brief or answer key until its reuse plan
  permits release. Do not reuse a published task as an unseen holdout.
- Keep the library-choice comparison in its own study and config. Do not
  interpret starter-only bundle sizes as an ecosystem comparison.
