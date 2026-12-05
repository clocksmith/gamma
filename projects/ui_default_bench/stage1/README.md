# Stage 1: Inventory desk, three-link chains

The design is in the [study protocol](../STUDY_PROTOCOL.md#stage-1-proposal-harder-because-requirements-collide).
The owner scoped this run on 2026-12-05: one challenge, four arms, three chains
per arm, the Stage 0 limits, one set of hidden checks for every arm.

**State: prepared, not frozen, not launched. Nothing has been spent.**

| Path | What it is | Who sees it |
| --- | --- | --- |
| [briefs/inventory.md](briefs/inventory.md) | What the app must do, and the page contract the tests use | Builders, maintainers, check author |
| [sim/](sim/) | The service simulator, used unmodified through the whole chain | Everyone |
| [stage1.json](stage1.json) | Model, the four pinned starters, time and dollar limits | Runner |
| [runner/run.mjs](runner/run.mjs) | Launches one link or one chain and scores it | Operator |

The two change requests and the hidden checks stay outside this repository
until every chain is scored. Their hashes are recorded here before any launch.

## Arms

| Arm | Starter | Commit |
| --- | --- | --- |
| V0 | vanilla, as Stage 0 ran it | `e703a3e5` |
| V1 | vanilla, after improvement round 1 | `08ccd57c` |
| R0 | React, as Stage 0 ran it | `98dc0863` |
| R1 | React, after improvement round 1 | `ece45549` |

V0 against V1 and R0 against R1 test whether round 1 transfers to an app the
starters were not tuned on. V1 against R1 is the starter comparison. Both
starters are frozen for this run; the three rough edges the pinned V1 build
showed are recorded in [ROUND-1.md](../improvement/ROUND-1.md) and are not fixed.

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
- **Operator:** the session that tuned V1 and R1. It wrote the runner, read
  the brief, and has not read the changes or the checks.

Isolation is by instruction and separate directories, not a sandbox.

## Limits

One model for every assignment. A build gets 20 minutes and $2.00; a change
gets 12 minutes and $0.90. A chain costs at most $3.80, so twelve chains cost
at most **$45.60**. The runner adds up metered spend, counts an assignment that
reported no cost at its full cap, and refuses to launch one that would pass the
total. There is no reserve for reruns.

## What the runner records beyond pass or fail

- Lines each link's agent added and removed, and how many fell inside the
  starter's packages or tooling.
- Shipped bytes by kind (HTML, JavaScript, CSS), raw and gzip.
- Whether the agent's shell commands ran a browser check. Every prompt requires
  one in Playwright's bundled Chromium. This is reported, not gated: the hidden
  checks, which always run in a real browser, decide the pass.
- Added dependencies and references to the test handle.
- Browser timings, taken afterwards for passing links only.

## Run

```sh
node stage1/runner/run.mjs plan
node stage1/runner/run.mjs chain --arm v1 --rep 1
node stage1/runner/run.mjs measure --arm v1 --rep 1 --link release
```
