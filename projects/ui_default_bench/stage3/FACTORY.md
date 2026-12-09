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
   checks. No scored run starts with these checks unvalidated.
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
public template.

## Score without changing the test

- Build, change, and change again. Each fresh builder receives the last
  submitted source plus the currently released request. The scored runner starts
  a new Git history for that worktree after installing the current request or
  fault, so earlier commits are not part of the agent's checkout. Builders must not
  receive hidden tests, future requests, reviewers' notes, or another arm's
  checkouts. Check the exact submitted commit, not whatever is at HEAD.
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
