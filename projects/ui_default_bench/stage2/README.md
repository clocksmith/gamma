# Stage 2: a fresh task, production builds, serial timing

**State: being prepared. Not frozen, not launched, nothing spent.**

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

## Still to do before the freeze

- Task author: brief, simulator, two change requests, notes.
- Check author: hidden checks, two reference apps, planted defects, the list
  of required check ids, validated against both a root-served build and the
  harness bundle.
- One end-to-end pass of the runner on a reference app in each delivery.
