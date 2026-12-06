# Stage 1: Inventory desk, three-link chains

The design is in the [study protocol](../STUDY_PROTOCOL.md#stage-1-proposal-harder-because-requirements-collide).
The owner scoped this run on 2026-12-05: one challenge, three arms, three
chains per arm, the Stage 0 limits, one set of hidden checks for every arm.

**State: frozen 2026-12-06 (see [SEALED.json](SEALED.json)). The owner approved the launch under the $34.20 cap.**

| Path | What it is | Who sees it |
| --- | --- | --- |
| [briefs/inventory.md](briefs/inventory.md) | What the app must do, and the page contract the tests use | Builders, maintainers, check author |
| [sim/](sim/) | The service simulator, used unmodified through the whole chain | Everyone |
| [stage1.json](stage1.json) | Model, the four pinned starters, time and dollar limits | Runner |
| [runner/run.mjs](runner/run.mjs) | Launches one link or one chain and scores it | Operator |

The two change requests and the hidden checks stay outside this repository
until every chain is scored. `run.mjs freeze` records the SHA-256 of the brief,
simulator, config, runner, changes and checks in `SEALED.json`. The runner
recomputes them before every launch, score and measurement and stops if any
differ. The freeze is refused once a run exists.

## Arms

| Arm | Starter | Commit | How it is delivered |
| --- | --- | --- | --- |
| V1 | vanilla, TypeScript built with Vite | `08ccd57c` | three npm commands, then `example/dist/web` is served |
| V2 | vanilla, plain JavaScript, no dependencies, no build | `5158422a`, the repaired successor of `deee9bf` | no command; the repository root is served and `/example/` is opened |
| R1 | React | `ece45549` | three npm commands, then `example/dist/web` is served |

V2 against V1 tests whether the plain-JavaScript starter improves on the
TypeScript one. Both against R1 is the comparison with React. The Stage 0
revisions of both starters (V0, R0) are not run.

V1 and R1 are frozen as round 1 left them; the three rough edges the pinned V1
build showed are recorded in [ROUND-1.md](../improvement/ROUND-1.md) and are
not fixed. V2 was converted and repaired from a code audit by a session that
was told not to read the Inventory brief, simulator, changes or checks.

Every arm gets the same brief. Only the lines that say how the starter is
built and served differ; they come from `deliveries` in
[stage1.json](stage1.json) and replace a marker in the brief.

A diagnose-and-repair link is not part of this run. The owner set it aside as
a separate run, started from a faulty snapshot with no clean Git history to
copy from.

## Chain

Ship, change, change again. Each link goes to a fresh headless agent that
inherits only the submitted source of the link before it. A link is assigned
only when the link before it passed, and the check for a later link reruns the
checks of every earlier link. A chain is reported by where it broke.

## Roles

- **Brief, simulator and change author:** one agent that saw the protocol and
  the Stage 0 briefs, and no starter.
- **Check author:** a second agent that saw the brief, the simulator, the
  changes and the author's notes, and no starter or build. It wrote two
  differently structured reference apps and planted defects to prove the
  checks pass and fail when they should.
- **Builders and maintainers:** one fresh headless agent per link.
- **Operator & launch authority:** prepared by the session that tuned V1 and R1;
  freeze and launch ownership is pending explicit owner/bus-lane assignment
  before running `run.mjs freeze`. It has not read the changes or the checks.

The operator has not read the changes, the check code or the reference apps.
It has seen the names of some checks and planted defects, in the check
author's progress log and summary report.

The check author validated the checks before the freeze: both reference apps
pass every check at every stage (44 at the first release, 58 after the first
change, 68 after the second), three times in a row, and all 58 planted defects
are caught. It reported four points where the brief leaves a behaviour open;
the checks accept either reading of each, so none decides a pass.

## Isolation

Every agent, and every command that runs submitted code (`npm install`, the
builds), runs under macOS `sandbox-exec`. Inside it the sealed changes and
checks, every other run, the starter and Gamma checkouts and the operator's
agent transcripts cannot be read or written; the assignment's own directory
can. The hidden check itself is trusted code and runs outside the sandbox.

Tested with planted install scripts: reads of the sealed directory, a sibling
run and this repository were all refused. Not tested: a paid agent launch
inside the sandbox. The network stays open, because `npm install` needs it, so
the rule against other network use is still by instruction.

## Limits

One model for every assignment. A build gets 20 minutes and $2.00; a change
gets 12 minutes and $0.90. A chain costs at most $3.80, so nine chains cost
at most **$34.20**. The runner reserves an assignment's full cap, under a lock,
before the agent starts, and replaces it with the metered cost when the agent
ends. An assignment that is running, was killed or reported no cost stays
counted at its cap. A launch that would pass the total is refused, and an
assignment that never finished is not relaunched. There is no reserve for
reruns.

## What decides a pass

A link passes only when all of these hold:

- the arm's delivery commands, if it has any, succeed from a fresh clone and
  the app's `index.html` is where the brief says;
- the simulator file is byte-identical to the frozen one;
- the hidden check exits cleanly, within its time limit, with a verdict matching the frozen required gate IDs for that link (and every prior link's gate IDs, with no duplicates, unexpected IDs, or stage mismatch), where both overall `pass` and every gate `pass` are true;
- `measure()` re-clones cleanly from the submitted link repo, verifies simulator hash and `BUILD_STEPS`, and records timings only when the verdict passes the same gate-completeness contract;
- no UI framework or state library was added to any `package.json` since the
  pinned starter (a fixed name list in the runner; other additions are
  reported, since the brief allows small utilities);
- no tracked file outside the simulator and the Markdown names the test handle
  `__sim`. This is a text match and does not catch a name built at run time.

## What the runner records beyond pass or fail

- Lines each link's agent added and removed, and how many fell inside the
  starter's packages or tooling.
- Shipped bytes, raw and gzip, over the files a browser fetched during the
  check. This is the figure compared across arms, since every arm runs the same
  check. It is the size of those files gzipped offline, not bytes on the wire.
  The two built arms also record the whole built app by kind (HTML,
  JavaScript, CSS); V2 has no built app to size.
- Every dependency added since the pinned starter, in any `package.json`.
- Whether any of the agent's shell commands names a browser check. Every prompt
  requires one in Playwright's bundled Chromium. This is a text match on the
  commands: it does not show a browser ran, and it is not evidence of one.
- Browser timings, taken afterwards for passing links only, and refused when
  load per core is above 0.5.

## Run

```sh
node stage1/runner/run.mjs plan
node stage1/runner/run.mjs freeze
bash stage1/runner/launch.sh v1 v2 r1        # every chain, three at a time
node stage1/runner/run.mjs chain --arm v1 --rep 1
node stage1/runner/run.mjs measure --arm v1 --rep 1 --link release
```
