# UI default bench: contract

**Status: draft 0, not frozen.** Nothing here has been run. Numbers marked
*proposed* are the owner's to change before the freeze. After the freeze this
file, [contract.json](contract.json), the [kernel](kernel/) and the harness are
hashed, and a change means a new contract version.

## Question

For a new interactive browser app, does React buy enough to be chosen before
the app is understood? The test compares rendering approaches on the same app.
It can come out for React, against React, or undecided.

The Reploid port is a separate case study of what one product shipped. Its
builds changed more than the rendering library, so they are not arms here.

## What every arm shares

Each arm builds the same app, called the workbench, from the same inputs:

- **Data:** [workspace.js](kernel/workspace.js) builds threads, messages, rows
  and tokens from a seed.
- **Events:** [feed.js](kernel/feed.js) decides which tokens arrive and when.
  It runs on deadlines measured from the start of a stream, so a slow arm does
  not slow it down.
- **Styles:** [workbench.css](kernel/workbench.css), used unmodified.
- **Page contract:** the element roles and `data-testid` names listed below.
- **Scenarios and scoring:** the harness drives every arm with the same script.

An arm owns everything else: how it holds state, how it updates the page, and
which libraries it ships. An arm may not edit the kernel, skip tokens, or delay
showing them beyond the next paint.

## Arms

| Arm | Built from | Purpose |
| --- | --- | --- |
| `dom` | `vanilla-web-starter` at a pinned commit | The approach being argued for |
| `react-matched` | `react-starter` at a pinned commit | Same architecture, React rendering |
| `react-free` | React 19 with the React Compiler, any state approach | The strongest React its builder can write |
| `solid` | SolidJS, any approach | Reference for fine-grained reactivity |

Pins are in [contract.json](contract.json). `react-starter` does not use the
React Compiler at its pinned commit; the matched arm adds it and records the
change.

**Builders.** Each arm is written by a separate agent that sees this contract
and the kernel, and not the other arms. The `react-free` and `solid` builders
are told to make their arm win. Because all arms live in one repository,
isolation is by instruction and separate checkouts, not by enforcement. Runs
before the freeze are therefore development runs.

**Equal tuning.** Every arm gets one build session and one tuning session after
calibration results are shown to its builder, on the same model with the same
time limit. After the scored run, anyone may send a change to any arm; reruns
are reported next to the original, never in place of it.

## Page contract

| `data-testid` | Element | Requirement |
| --- | --- | --- |
| `thread-filter` | `input` | Filters thread rows by case-insensitive title match on each input event |
| `thread-list` | list container | One `thread-row` per visible thread, in workspace order |
| `thread-row` | row, with `data-thread-id` | Click selects the thread; shows title and unread count |
| `transcript` | scroll container | Messages of the selected thread, in order |
| `message` | with `data-message-id`, `data-role` | One per message |
| `message-text` | inside `message` | Text content equals the message text exactly |
| `composer` | `textarea` | Accepts typing at all times |
| `send` | `button` | Appends the composer text as a user message and clears the composer |
| `token-count` | text, nested at least 8 elements below the app root | Total tokens received, updated with every token |
| `rows` | list container | Calibration only: one `row` per row, with `data-row-id` |

Each arm exposes `window.__bench` with `ready` (a promise that resolves when the
composer accepts input), `load(options)`, `startFeed(streams)` and
`runRows(operation)`. These call the kernel; they hold no rendering logic.

Unread counts rise when a token arrives for a thread that is not selected.

## Correctness gate

An arm that fails any item is reported as failing and is left out of the
performance comparison in that browser.

1. After every stream, each `message-text` equals the feed's expected text.
2. Composer text, caret position and selection are unchanged by streaming.
3. Focus stays in the composer while tokens arrive and threads update.
4. The transcript stays pinned to the bottom while the reader is at the bottom,
   and does not move when the reader has scrolled up.
5. An in-progress IME composition in the composer survives streaming.
6. Text typed in `thread-filter` keeps its caret while the list updates.
7. No uncaught errors or console errors.
8. After leaving a thread, its feed subscriptions and listeners are released
   (checked through the heap scenario's listener count).

Items 3 and 5 are checked in real Safari before any Safari claim is made.

## Scenarios

*All sizes are proposed.*

| Id | Name | Script | Role |
| --- | --- | --- | --- |
| S1 | Cold start | Load with 30 threads of 16 turns; wait for `ready`; type one character | Scored |
| S2 | Typing while streaming | Stream 1,500 tokens at 4 ms into the open thread and 1 token per 20 ms into each of 3 other threads, while typing 120 characters at 80 ms into the composer | Scored, headline |
| S3 | Thread switching | 40 clicks across threads with 16-turn transcripts | Scored |
| S4 | Retained memory | Warm up with 20 switches, then 10 batches of 20 switches; force collection and wait 500 ms after each batch | Scored |
| S5 | Filtering | Type 12 characters into `thread-filter` over 2,000 threads | Scored |
| S6 | Keyed rows | Create 10,000 rows, update every tenth, swap two, remove one, select one | Calibration only |

The harness checks that all tokens were delivered and shown, and records how
long each stream took to finish on screen. A run in which an arm showed less
text, or finished later than the feed, is reported with that fact.

## Measurements

- **Input to paint:** time from a key or click event to the next paint that
  includes its effect, read from the Event Timing API where the browser has it
  and from a frame callback otherwise. Reported separately from frame intervals.
- **Token to paint:** time from the feed handing over a token to the paint that
  shows it.
- **Cold start:** navigation start to `ready`, plus transferred bytes
  (gzip and Brotli), script evaluation time and the first typed character's
  paint.
- **Retained memory:** heap size after forced collection at the end of each
  batch. The result is the slope across batches 3 to 10 and the count of
  detached nodes and live listeners. A plateau and a rising baseline are
  different outcomes and are reported as such.
- **Main-thread work:** script time and long tasks over 50 ms.

## Environments

| Id | Browser | Use |
| --- | --- | --- |
| E1 | Pinned Chromium, no throttling | Reference |
| E2 | Pinned Chromium, 4× CPU slowdown; slow network profile for S1 | Repeatable stress test |
| E3 | Chrome on a physical Android phone | Required for any phone claim |
| E4 | Safari on macOS | Required for any Safari claim |
| E5 | Firefox | Correctness gate and S1 to S3 |

Throttled Chromium is not evidence about Android. Each claim names the
environment it was measured in.

## Runs and statistics

*Proposed.* Thirty scored runs per arm per environment after three discarded
warm-ups. Runs are grouped in blocks; each block runs every arm once in an
order drawn from a recorded seed. Each run uses a new browser context.

Results are the median per arm and the difference between arms with a 95%
bootstrap interval. Every run's raw output is kept.

## Primary outcomes and what counts as a difference

Named before any scored run. *Thresholds are proposed.*

| Outcome | Measure | A difference matters when |
| --- | --- | --- |
| P1 | S2 keystroke input to paint, 75th percentile | 16.7 ms or more (one frame at 60 Hz) and 20% or more |
| P2 | S1 time to `ready` in E2 | 100 ms or more and 10% or more |
| P3 | S4 retained-memory slope | Interval excludes zero and exceeds 50 KB per batch |
| P4 | Change cost (below) | 25% or more in review minutes, or in regressions, across the task set |

All other measurements are secondary. They are all reported, including every
loss, but they do not decide the outcome.

## Decision rule

For each primary outcome and environment, the result is one of:

- **Difference:** the interval lies wholly beyond the threshold.
- **No meaningful difference:** the interval lies wholly inside the threshold.
- **Inconclusive:** anything else. Inconclusive is not counted as a tie.

The claim "React does not earn the default" is:

- **Refuted** if a React arm that passes the gate shows a difference in its
  favour on P1 in at least two of E2, E3 and E4, or on P4.
- **Supported** if `dom` passes the gate in every environment, no React arm
  shows a difference in its favour on any primary outcome, and `dom` shows a
  difference in its favour on at least one.
- **Undecided** otherwise.

A React win on S6 or on one secondary measure does not refute the claim, and a
`dom` win there does not support it.

## Change cost

*Proposed.* Six small feature requests, written by an agent that sees only the
page contract. For each request and each of `dom`, `react-matched` and
`react-free`, three fresh agents each make the change once. A third agent
writes a regression suite from the contract before any change is made.

Scored per change: regression failures, and minutes the owner spends reviewing
the diff to the point of accept or reject, taken from a timer. The reviewer
cannot be blinded to the arm; the report says so.

## Publication

The harness, the kernel, every arm, every raw run and this contract's history
are public whichever way the result goes.
