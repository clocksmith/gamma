# Stage 0: the 12-build screen

The rules are in the [study protocol](../STUDY_PROTOCOL.doc.jsonl#stage-0-the-12-build-screen).
This directory holds what the screen runs on.

**State: run and scored. See [RESULT.md](RESULT.doc.jsonl). The freeze is recorded in [SEALED.json](SEALED.json).**

| Path | What it is | Who sees it |
| --- | --- | --- |
| [briefs/](briefs/) | What each app must do, and the page contract the tests use | Builders, maintainers, check authors |
| [sim/](sim/) | Service simulators the apps use unmodified | Everyone |
| [stage0.json](stage0.json) | Model, pinned starters, time and dollar limits, meaningful differences | Runner |
| [runner/run.mjs](runner/run.mjs) | Launches one assignment and scores it | Operator |
| [SEALED.json](SEALED.json) | Hashes of the change requests and hidden checks | Everyone |

The change requests and the hidden checks stay outside this repository until
every run is scored. Their hashes are recorded first.

## Roles

- **Brief and change author:** the operator session.
- **Check authors:** one independent agent per app. Each saw the brief, the
  simulator and the change request, and no starter or build. Each also wrote
  two differently structured reference apps to prove its checks pass, and
  planted defects to prove they fail.
- **Builders and maintainers:** one fresh headless agent per assignment, with
  no shared memory, no other tools than files and a shell, and no view of the
  checks, the other arm, or other runs.

Isolation is by instruction and separate directories, not a sandbox. Each
agent's full event stream is kept, and `node runner/report.mjs` lists every
path outside its repository that an agent's tool calls named, any added
dependency and any reference to the test handle.

## Limits

One model for every assignment. A build gets 20 minutes and $2.00; a change
gets 12 minutes and $0.90. Twelve builds and up to twelve changes cost at most
$34.80. The owner's ceiling is $40; the rest is kept for reruns after host
faults, as the protocol defines them.

## Run

```sh
node stage0/runner/run.mjs build  --app inbox --starter vanilla --rep 1
node stage0/runner/run.mjs score  --app inbox --starter vanilla --rep 1 --stage release
node stage0/runner/run.mjs change --app inbox --starter vanilla --rep 1
node stage0/runner/run.mjs score  --app inbox --starter vanilla --rep 1 --stage change
```
