# Stage 2: a fresh task, production builds, serial timing

**State: run complete, 2026-12-07. See the [results](RESULT.doc.jsonl).** Two arms, four chains each: eight chains, 24 steps, $12.80 spent of the $30.40 cap. This page describes the design; where the run differed from the first plan, it says so.

Owner direction, 2026-12-06, after [Stage 1](../stage1/RESULT.doc.jsonl): preserve
Stage 1, fix the overbroad `__sim` rule, reproduce the shared release bug, then
freeze a fresh task with matched production builds and serial browser timing.

## What changes from Stage 1

- **A new task**, the panel board editor, written by a task author that saw no
  starter, no build and no Stage 1 result. Stage 1's Inventory desk is now a
  known task and is not reused.
- **Every arm is judged and measured as a production build.** R2 builds with
  its own Vite, TypeScript and React Compiler pipeline. V2 has no build, so the harness bundles
  and minifies its page with esbuild (pinned in
  [runner/package.json](runner/package.json)) before the hidden check runs.
  The bundler belongs to the harness: the builder does not get it and the
  starter does not gain a dependency. The hidden check runs against the bundle,
  so what passes is what is measured.
- **The `__sim` rule covers application source only.** A builder's own tests
  and tools may drive the simulator.
- **Browser timings are taken serially** after all chains are scored:
  `runner/measure-all.mjs` measures one passing link at a time in a seeded
  random order and waits while load per core is above 0.5. The reported run
  used a seed chosen so that the order strictly alternates the arms; the
  [results](RESULT.doc.jsonl#measurement-order) say how.
- **Scoring, timing and inheritance are pinned to the submitted commit.** Each
  clones the repository, checks out the commit the link's record names, and
  stops if that is not what it got. The score and the timing receipt record
  the commit.
- **Every eligible link gets a timing receipt or a stated failure.** A
  measurement with no valid timings writes `valid: false` with the reason and
  exits 2. The wrapper exits 0 only when every passing link has a valid
  receipt for its submitted commit, and reports the rest as failed or missing.
- **A check that does not return a complete verdict is a harness fault**, not
  a failed link: the scorer exits 2, the chain stops, and the launch driver
  exits 2 if any chain ended without a result.

Chain shape, per-step limits, hash freeze and spend rules are those of
[Stage 1](../stage1/README.md). The first two freezes named three arms (V1
`08ccd57c`, V2 `5158422a`, R1 `ece45549`; nine chains, at most $34.20) and never
launched. On 2026-12-07 the study was pinned again to two arms, V2 `b4ec520b`
and R2 `a93843f2` (React with React Compiler), four chains each: eight chains,
at most $30.40, with builders in a Linux Docker sandbox. That is what ran.

## Seals

| Seal | Gamma commit | What it covers |
| --- | --- | --- |
| [SEALED.first-freeze-5355c45c.json](SEALED.first-freeze-5355c45c.json) | `5355c45cd` | First freeze: config, brief, simulator, `run.mjs`, the bundler lockfile, changes and checks. Never launched. |
| Second freeze (in Git history) | `ef2dac59d` | The same brief, simulator, changes and checks, byte for byte, with the fixed `run.mjs`, the timing wrapper `measure-all.mjs`, `launch.sh` and `package.json` added, and `requiredTimings` in the config. Never launched. |
| Third freeze (in Git history) | `0c0783d5a` | The two-arm config and the Linux Docker sandbox in `run.mjs`. The other 26 sealed files are unchanged. Never launched. |
| [SEALED.json](SEALED.json) | `dcc6a0550` | One more `run.mjs` change: `--init` dropped from the Docker arguments. The run used this seal. |

The first freeze was superseded before any launch because the runner scored
and timed whatever a run's repository had at `HEAD`, a failed measurement
exited 0, and the timing wrapper was outside the seal.
`node --test stage2/runner/pipeline.test.mjs` exercises each of these on a
disposable fixture with no agent and no spend: seven tests, all passing on the
sealed runner and all failing on the first-frozen one.

## The task and its checks

- **Brief and simulator:** [briefs/editor.md](briefs/editor.doc.jsonl) and
  [sim/editor-service.js](sim/editor-service.js). Panels are edited in place
  while other users reorder, insert and remove them and while slow saves and
  detail loads answer late; undo and redo cover the user's own confirmed edits
  and moves. The first change adds duplicate and delete; the second adds a
  split view of the same board. Both changes are sealed outside the repository.
- **Hidden checks:** 66 at the first release, 84 after the first change, 94
  after the second. Two differently structured reference apps pass every check
  at every stage, also after bundling and minifying, three runs in a row. All
  103 planted defects are caught and leave every unrelated check passing.
- **One assertion is recorded, not gated:** that an in-progress IME composition
  survives when the panel being typed in is itself moved. A React build may
  have to restore focus after such a move, which cannot keep a composition, so
  the operator kept it out of the pass decision. It is reported per link as an
  observation. Focus, text, caret and selection in that case are gated.
- **Open readings:** the check author listed twelve places where brief,
  simulator, changes and notes leave a behaviour open. Each is either accepted
  both ways or not tested. One is enforced from the brief's contract table
  although the author's notes call the state unspecified: the panel list
  exists and has `aria-busy="true"` until the board loads.
- **Runner, end to end:** a reference app placed in a clone of the V2 starter
  went through the harness bundle and the scorer with all 66 checks passing.
  The built-app path is the one Stage 1 ran.
- **Measured in the run:** all eight first releases finished inside the
  20-minute limit and passed; no step timed out.
