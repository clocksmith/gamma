# Stage 2: a fresh task, production builds, serial timing

**State: frozen 2026-12-06 (see [SEALED.json](SEALED.json)). Not launched, nothing spent. The launch waits for the owner's approval of the $34.20 cap.**

Owner direction, 2026-12-06, after [Stage 1](../stage1/RESULT.md): preserve
Stage 1, fix the overbroad `__sim` rule, reproduce the shared release bug, then
freeze a fresh task with matched production builds and serial browser timing.

## What changes from Stage 1

- **A new task**, the panel board editor, written by a task author that saw no
  starter, no build and no Stage 1 result. Stage 1's Inventory desk is now a
  known task and is not reused.
- **Every arm is judged and measured as a production build.** V1 and R1 build
  with their own Vite configuration. V2 has no build, so the harness bundles
  and minifies its page with esbuild (pinned in
  [runner/package.json](runner/package.json)) before the hidden check runs.
  The bundler belongs to the harness: the builder does not get it and the
  starter does not gain a dependency. The hidden check runs against the bundle,
  so what passes is what is measured.
- **The `__sim` rule covers application source only.** A builder's own tests
  and tools may drive the simulator.
- **Browser timings are taken serially** after all chains are scored:
  `runner/measure-all.sh` measures one passing link at a time in a seeded
  random order and waits while load per core is above 0.5.

Arms, limits, chain shape, isolation, hash freeze and spend rules are those of
[Stage 1](../stage1/README.md). The arms are V1 `08ccd57c`, V2 `5158422a` and
R1 `ece45549`; nine chains cost at most $34.20, which the owner has not yet
approved for this stage.

## The task and its checks

- **Brief and simulator:** [briefs/editor.md](briefs/editor.md) and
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
- **Not measured:** whether the first release fits the 20-minute limit. It is
  larger than Inventory desk and no agent has built it.
