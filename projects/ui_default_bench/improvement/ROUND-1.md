# Improvement round 1: both starters, from the Stage 0 builds

**Status: development evaluation, 2026-12-05. Not a scored comparison.** After pausing on
2026-12-05 to improve both starters (`V1`, `R1`), Stage 1 is now prepared (unfrozen, $0 spent)
in [stage1/README.md](../stage1/README.md).

## Evidence used

The six vanilla first releases and six changes from [Stage 0](../stage0/RESULT.md), all of which
passed. What they showed (n of 6 first releases):

- 6 of 6 rewrote the starter's browser smoke test, edited its boundary policy to import the supplied
  service, and deleted the whole task example. All six change agents could not get the full gate
  green because formatting flagged the supplied change request.
- 6 of 6 hand-wrote a listener set; 0 of 6 used `createSignal`; 5 of 6 listed every DOM update by
  hand per change type.
- Each put 425 to 581 lines of controls into the reusable UI package, because screens were not
  allowed to create elements. The three spreadsheets built near-identical grids; the three
  inboxes built the same composer, message log, filter group, list row and search field.

## What changed in vanilla (V0 `e703a3e5` to V1 `08ccd57c`)

| Change | Why |
| --- | --- |
| `scope.bind(store, select, apply)`, typed emitter, `scope.subscribe` that passes the event, `keyedList().get(key)` | Each view declares the slice it shows; no shared render function |
| `createHistory` in core | 3 of 3 spreadsheets wrote an undo stack |
| UI controls: text field, composer, toggle group, status, selectable list, log, grid, split layout | Rebuilt by every agent that needed them |
| `services` layer for supplied modules, not formatted; `controls` layer for app-owned controls | Stops policy edits and app code landing in the shared package |
| Smoke test checks any app, then runs the app's own steps; fails if those steps never operate the app | Stops the rewrite without losing the forced browser journey |
| Formatting limited to starter-owned paths; gate prints a line per step; `check:quick` | Supplied files no longer break the gate |
| Guide: where code goes, how state reaches the DOM, what each control renders | |

The checking advice in the two starters' guides was also made the same (a confound in Stage 0).
After the development check below, V1 also gained `createStore` and `followAfterLoad` in core,
shared with React; the vanilla builds below ran on `78c6ff83`, before that addition.

## What changed in React (R0 `98dc0863` to R1 `ece45549`)

The six React builds showed the same friction (6 of 6 rewrote the smoke test, edited the boundary
policy and formatting list, deleted the task example, and put 414 to 599 lines of app components
into the shared package) and their own repeated work: 6 of 6 hand-wrote an external store, an
event buffer for the first load and a stale-load guard, and store ownership under StrictMode was
done three different ways.

R1 gets the same gate, layer, formatting and guide changes as V1, the same controls as React
components, and `createStore`, `followAfterLoad`, `createHistory` in core with `useStoreSelector`,
`useOwned`, `useLatest` and `useFollowBottom` in the UI package.

## Development check

Fresh agents (same model as Stage 0, run as subagents of the operator session, not through the
Stage 0 runner) built the two Stage 0 apps on the changed starter. Scored with the Stage 0 hidden
checks, which are no longer sealed.

| Starter commit | App | Hidden checks | Lines authored | Lines inside `packages/` | Tool or policy lines changed | JS gzip |
| --- | --- | --- | --- | --- | --- | --- |
| V0, Stage 0 (three each) | inbox | 3 of 3 pass | 1,128 to 1,288 | 530 to 581 | every build | 6.6 to 7.2 KB |
| V0, Stage 0 (three each) | sheet | 3 of 3 pass | 886 to 941 | 425 to 468 | every build | 5.9 to 6.1 KB |
| `a59fd6e0` (first attempt) | inbox | **fails 4 of 29** | 459 | 0 | 0 | 5.0 KB |
| `a59fd6e0` (first attempt) | sheet | passes | 641 | 0 | 1 | 5.7 KB |
| V1 `78c6ff83` | inbox | passes | 569 | 0 | 0 | 8.1 KB |
| V1 `78c6ff83` | inbox | passes | 616 | 0 | 0 | 7.9 KB |
| V1 `78c6ff83` | sheet | passes | 381 | 0 | 0 | 7.6 KB |
| V1 `08ccd57c` (the pinned commit) | inbox | passes | 833 | 0 | 0 | 8.3 KB |
| R0, Stage 0 (three each) | inbox | 3 of 3 pass | 1,253 to 1,333 | 570 to 599 | every build | 72.6 to 72.8 KB |
| R0, Stage 0 (three each) | sheet | 3 of 3 pass | 987 to 1,043 | 414 to 443 | every build | 71.9 to 72.5 KB |
| R1 `ece45549` | inbox | passes | 579 | 0 | 0 | 73.8 KB |
| R1 `ece45549` | sheet | passes | 429 | 0 | 0 | 73.3 KB |

The first attempt made things worse before it made them better:

- Its smoke test passed on page load alone. The inbox agent stopped without driving the app and
  shipped a mislabelled message that a real journey would have caught. In Stage 0 the forced
  rewrite of the smoke test had been doing that job.
- The new app-controls layer may create elements, so that agent wrote the whole app as one
  297-line control and used none of the new pieces.
- The formatting gate covered the supplied service, so the agent reformatted it.

V1 fixes those three, and R1 was built with the fixes from the start. On V1, the two inbox builds used `bind` (5 and 6 bindings) and six or seven
of the shipped controls; the spreadsheet used `createGrid`, `createHistory`, `createStatus` and
`bind`. On R1 both builds used the store, `followAfterLoad`, `useOwned` and the shipped controls.

## What this does and does not show

- It shows V1 and R1 remove the starter work every Stage 0 agent repeated, and that agents use the new
  pieces when the guide says what each renders.
- It does not show transfer. The controls were mined from these two briefs, so these builds are a
  regression check, not a test on unseen work. The protocol's transfer test, a different app with
  no hint of the fix, is still owed; the Stage 1 challenges are the place for it, with the old and
  new starters as arms.
- Shipped JavaScript rose by about 1 to 2 KB gzip in both starters. The gap between them is
  unchanged: about 8 KB against about 73 KB.
- Both starters now write about the same amount of app code for these two apps (381 to 616 lines).
  The round removed repeated starter work from both; it did not separate them.
- The pinned V1 commit has one build. It used `createStore` and `followAfterLoad`, and wrote more
  than the earlier V1 inbox builds (833 lines against 569 and 616): a 243-line store, and its own
  88-line thread list because `createSelectableList` joins label and marker without the comma the
  brief's accessible name needs. It also reset the log's Tab stop and hand-wrote types for the
  supplied `.js` service. These are recorded for round 2, not fixed: V1 and R1 are unchanged.
- The R1 spreadsheet build did not run its browser smoke. The operator prompt said not to use the
  installed Chrome and the agent read that as no browser; it checked in jsdom only and still
  passed the hidden checks. The Stage 1 runner must record that the browser smoke ran and fail a
  release where it did not, instead of relying on prompt wording.
- Ten builds, one model, an operator-session harness. Time and cost were not measured.
