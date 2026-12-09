# Starter study: protocol

**Status:** This is the historical protocol for the starter studies. See the
[results index](README.md) for completed stages and the status of the next
study. In scored arms, agents write the application code; the human owner
approves the task and spending separately.

## Stage 3 owner decisions

1. Approve the exact brief, changes, sealed checks and controls, and the two
   independent reviewers' reports before the task is frozen. An edit after
   approval requires a new review and approval.
2. Approve per-step and per-provider spending ceilings before launching the
   scored study. A practice-run reservation is not scored-run approval.
3. Approve the exact sanitized material that will go public. This is separate
   from approval to run the study.

Keep the unseen materials in a private workspace. The runner, not an agent's
prompt, must keep hidden checks, future changes, and other submissions out of
a builder's view. [Stage 3 factory guide](stage3/FACTORY.md)

## Two experiments, kept apart

1. **Improve the starters.** Find where agents fail, fix the starter, and keep
   only the fixes that transfer.
2. **Judge the starters.** Score frozen starters once on sealed work they were
   never tuned on.

If the same apps and tests did both jobs, the result would be a starter that
wins this benchmark and says little about how LLMs write software.

## Question

Can a starter that learns from agent failures make fresh agents ship and change
real browser apps faster, with fewer regressions and a lower runtime cost, than
strong React alternatives?

The ambition is to win everywhere. The experiment has to let React win
anywhere.

## What is and is not the paper

- The streaming workbench runtime pilot was drafted, never run, and removed
  after Stage 0.
- The Reploid port is a separate production case study.
- Neither is the paper alone. The paper is about what happens when a new agent
  inherits the starter, and then another agent inherits its code.

## App families

Evaluation versions use different product details and change requests from
anything used to improve the starter.

| App | First release | Sealed follow-up change |
| --- | --- | --- |
| Support inbox | Filters, independent drafts, streaming replies, unread state | Add concurrent replies and cancellation without stealing focus, moving a reader's scroll position, or updating the wrong thread |
| Inventory and pickup desk | Search, reservations, staff handoff, account switching | Add optimistic inventory edits, conflicts and retries; stale work must never bleed into another account |
| Spreadsheet review tool | Editable cells, formulas or derived totals, keyboard navigation, undo | Add rectangular paste and grouped undo without breaking IME, selection or totals |
| Visual workflow editor | Graph canvas, inspector, keyboard actions, saved state | Add multi-select and edge reconnect with undo while preserving viewport and inspector state |

**Briefs.** A brief specifies user behavior, not the component tree or state
store. All arms share fixtures, a deterministic service simulator and
accessibility requirements.

- For the shipping experiment, the brief does not give away architecture or UI
  implementation. Supplying those is part of a starter's value.
- For the runtime experiment, arms are matched on behavior, content, visual
  constraints and browser workloads.

## Stage 0: the 12-build screen

Stage 0 runs before any starter is changed. **It decides whether to invest in
the rest of the study. It does not decide what the paper may claim**, and its
rule below is a spending rule, not statistical evidence.

### Design

- **Apps:** the support inbox and the spreadsheet review tool. The inbox
  stresses concurrent updates, focus and scroll. The spreadsheet gives React a
  credible chance to win on complex UI state.
- **Starters:** V0 and R0 as shipped. The React starter does not use the React
  Compiler, and the report says so.
- **Builds:** two apps × two starters × three independent builds, 12 in all.
- **Change:** each passing build goes to a fresh agent for one surprise change.
- **No starter tuning** until all 12 runs are recorded.
- Failed and over-budget runs are kept and reported. Lines of code are not
  used as a measure of quality.

### Freeze

The starter commits, the runner, the briefs, the simulators, the change
requests and the hidden checks are frozen together, by hash, before the first
assignment starts. Nothing is re-pinned to a newer commit after that.

### Pairing and timing

- Builds run in pairs: one per starter on the same app at the same time, with
  the arm that starts first alternating. Retries and timeouts are logged.
- Running in pairs does not make contention equal, so agent time is reported
  with the machine load recorded beside it.
- Browser timings are taken afterwards, one finished app at a time, in a
  seeded random order, on a quiet machine. They are never mixed with agent
  build time.

### Host faults and reruns

- A pair starts only when the machine's one-minute load is at or below one per
  core. The wait is logged.
- A whole pair is rerun only for a documented host fault: a model API outage,
  authentication failure or rate-limit refusal; an unreachable package
  registry; the machine sleeping, crashing or logging out; or a runner defect
  that stops the assignment. Both arms of the pair are rerun, and the faulted
  runs are kept and reported.
- An assignment that reaches its time or dollar limit is a result, not a
  fault. It is never rerun.

### Hidden checks

- The checks are written from the brief alone and must pass on two reference
  apps with different structures, one imperative and one that re-renders from
  state, so they do not prescribe how an app is built.
- Seeded defects must fail them.
- The retention check grades growth after warm-up and after returning to the
  same state. It does not grade absolute node counts or say how an app must
  clean up.

### Shared test contract

- Frozen: user-facing roles, labels, keyboard behavior and deterministic event
  schedules.
- Free: layout and architecture.
- The check author sees only the brief. The builders do not see the checks.
- The checks include repeated switch or mount cycles, a return to the same UI
  state, and inspection for growing detached trees and live subscriptions.

The node growth seen in the Reploid case study is the reason to test for
retention. It is not yet proof of what retained those nodes.

### Primary outcome

Joint passes: the first release and the surprise change both pass, counted out
of all six assignments per starter. Results are shown paired by app.

### Advance rule

Go on to the later stages if either holds:

- vanilla has at least two more joint passes than React and does not lose an
  app outright; or
- joint passes tie, vanilla has a meaningful advantage on both apps, and there
  is no material runtime or correctness regression.

### Meaningful differences for this screen

The thresholds are in [stage0.json](stage0/stage0.json) under `meaningful`, and
that file is the only place they are set. Time and tokens are scored
separately. Comparisons are between equivalent behavior and completed work,
not smooth frames alone.

### Budget

- 20 minutes per build and 12 minutes per change, with the same pinned model
  in both arms. That is up to 6.4 agent-hours before parallelism.
- The owner approved a ceiling of $40 on 2026-12-04. A build is capped at
  $2.00 and a change at $0.90, $34.80 in all, which leaves $5.16 for reruns
  after host faults ($0.04 went on one command-line probe before the freeze).
  Reruns stop when the ceiling is reached. The runner caps each assignment;
  the running total is read from the report, not enforced by the runner.
- The check authors ran inside the operator's own session, which is not
  metered in dollars. Their cost is outside this ceiling and is reported as
  token counts.
- Review: the pass gate is automated. Equivalent submissions in both stacks
  are spot-reviewed.

### After the screen

- If there is a signal, an independent React advocate gets one matched-budget
  attempt with idiomatic React before any conclusion is drawn.
- If React wins on the spreadsheet, that is published. If only bytes win, the
  report says only bytes won.
- No Stage 0 brief, change or answer key becomes final evaluation material.
- The pickup desk and the workflow editor are kept for the later study.

## Stage 1 proposal: harder because requirements collide

**Status: scoped and prepared on 2026-12-05 in [stage1/README.md](stage1/README.md);
not frozen, nothing spent.** Owner direction on 2026-12-05: the challenges need
to be a lot more challenging and more varied.

Stage 0 stays frozen and is reported as it lands. Four first releases passing
does not show the screen is too easy; the surprise changes by fresh agents are
the part that tests maintenance. If both arms pass those cleanly, the report
says the screen did not separate the starters on correctness.

Design:

1. **Difficulty comes from colliding requirements, not size.** Each app has a
   different failure mode.

   | Challenge | The collision |
   | --- | --- |
   | Inventory desk | A reservation times out after the server committed it, and the user switches accounts before the reply. Recover without a duplicate reservation and without leaking it into the new account. |
   | Visual editor | Reconnect edges after a multi-select drag, then undo, keeping inspector focus, the viewport and the saved document. |
   | Live operations console | Events arrive out of order during a reconnect while the user filters and pins a row. Stay responsive, keep the selection, converge to the right state, replay no action. |
   | Shared notes | Remote edits merge into text being typed. Keep the caret; queue offline and replay once. |

2. **Three links per chain:** ship, change, change again. Each change goes to
   a fresh agent that inherits the code. At least one change per chain forces
   the agent to work with the first agent's state design. A change is judged
   as hard as the first build, and every earlier check reruns.
3. **Replicate chains with fresh builders** before adding challenges, so a
   starter effect can be told apart from one agent's architecture choice.
4. **Report where each chain breaks**, counted against the original
   assignment.
5. **No calibration on scored tasks.** Difficulty is tuned on sibling briefs.
   The real challenges are frozen before either arm runs. A clean sweep is an
   honest result.
6. **The library-allowed comparison is separate**, with the same dependency
   freedom in both arms.
7. **Same independence rules as Stage 0:** check authors who never see a
   build, two differently structured reference apps, planted defects, one
   freeze.

Failures on these development challenges feed the improvement loop. The
improved starters are then tested on sealed variants that do not repeat the
same examples.

Scoped for the Inventory desk challenge in [stage1/README.md](stage1/README.md)
(12 chains across `V0`, `V1`, `R0`, `R1`, `$45.60` hard ceiling, awaiting owner
freeze and launch confirmation). No weaker builder model is added to Stage 0.

## Arms

| Arm | What it is | Used for |
| --- | --- | --- |
| V0 | Current vanilla starter, pinned | Baseline for the vanilla line |
| R0 | Current React starter, pinned | Baseline for the React line |
| V1, V2, … | Vanilla starter after each improvement round | The causal claim, against the matching R revision |
| R1, R2, … | React starter after each improvement round, same tuning budget | The causal claim, against the matching V revision |
| Free React | Strong idiomatic React with the Compiler | Tests whether vanilla only beats our own React starter |
| Free DOM | Added only if the claim becomes DOM versus React | Needed for that claim and no other |

The paper's causal claim compares equally tuned V and R. That is a claim about
starters. A claim about DOM versus React needs the free DOM arm as well.

## Improvement loop

The loop starts only if Stage 0 says to advance, and it works from the failures
Stage 0 recorded.

1. **Pin V0 and R0.**
2. **Start from Stage 0.** Its runs show where agents get stuck, what they
   duplicate, what reviewers have to explain, and what breaks on the next
   change. Stage 0 sizes the study; it proves nothing.
3. **One failure, one upstream change.** An agent proposes the smallest
   reusable code, test or guide change. A separate verifier owns the regression
   test, and the proposal cannot lower its bar. The starter gets no
   benchmark-specific components, task names, fixture answers or hidden tests.
   React gets the same tuning budget and access to its own development
   failures.
4. **Transfer before keeping.** A fresh agent must handle the same class of
   failure on a different app without being told about the fix. If that does
   not improve, or the fix adds more weight and confusion than it removes,
   revert it.

   Example: an agent forgets to stop work after an account switch. The starter
   gets a clearer ownership rule or a smaller cancellation primitive. The test
   is whether a later agent, on another app, stops the work unprompted.
5. **Bounded rounds.** Keep V0, V1, V2 and the matching React revisions, with
   what changed and why. Where there is a gain, rerun selected development
   tasks with only the new guides, or only the new runtime helpers, to see
   which bought it.
6. **Freeze the finalists and score once.** An independent author seals the
   final briefs, surprise changes and acceptance tests. Fresh builders do not
   see other arms. Fresh maintainers inherit the submitted repositories.
   Models, tools, time ceilings and token ceilings are matched across arms.
   Nothing is tuned against the scored set. A second final run after tuning
   needs a new holdout.

Agents proposing changes does not establish self-improvement. Each useful round
has to let a later agent do better on work the earlier one never saw.

## Measurements

- **Shipping speed.** Time, tokens and cost to the first build that passes
  independent end-to-end tests, starting from install. Failures at the budget
  cap are reported. Successful runs are not compared alone.
- **Iteration speed.** Time and tokens to land a surprise change, plus rework,
  and regressions. A second change lands on
  top of the first, to see whether complexity compounds.
- **Understandability by a fresh LLM.** Given the repository and a fixed
  budget, it must find the owner of a state transition, explain who cancels the
  work, trace why a bug occurs, and predict which cases a proposed change
  affects. Answers are scored against a source-backed key. It then fixes one
  bug. Good explanations without a successful change are not enough.
- **Maintainability and size.** First-party shipped source, with starter and
  app code counted separately; dependency count; shipped bytes; modules touched
  per accepted change; duplicated responsibilities introduced over time. Fewer
  lines alone is not a win.
- **Runtime.** Cold time to usable input, transferred and evaluated JavaScript,
  input latency under actual work, completed work per second, and retained
  heap after repeated navigation. Measured on a physical Android phone and
  real Safari as well as a repeatable Chromium profile. A smoother UI that did
  less work does not count.
- **Correctness and resilience.** Keyboard, focus, IME, screen-reader
  semantics, session isolation, races, reload and recovery, and offline
  behavior where the brief requires it. Serious failures are gates, not
  penalties a small bundle can offset.
- **Cost of improving the starter.** Tuning, verification and reviewer effort
  are counted. The report states how many later apps or changes it takes to
  earn that cost back.

## Scoring rules for the preregistration

- **Ship and survive.** The headline count, per starter, is how many of all
  assigned apps both ship and survive the next change. Maintenance is not
  compared only on the apps that shipped: a starter that ships 4 of 10 and
  maintains all 4 has not beaten one that ships 9 and maintains 7.
- The two stages are also reported separately.
- Three edits to one codebase are not three independent builds.

## What counts as a win

The improved vanilla starter beats its own frozen baseline on unseen work, and
then beats equally improved React on time to accepted builds or changes,
without materially worse correctness or runtime on the frozen measures.

- Every metric React wins is shown.
- If vanilla wins only on bytes, that is the paper.
- If vanilla improves and React improves as much, the win belongs to the
  improvement loop, not to vanilla.

## Claim boundary

This study can show which starter works better with agents. It has no human
arm and makes no claim about human developers.

## First moves

1. Keep the current runtime harness.
2. Write the Stage 0 briefs, shared test contract and hidden checks for the
   inbox and the spreadsheet.
3. Get the dollar ceiling approved, then run Stage 0.
4. If Stage 0 says to advance, run the React advocate challenge, then the
   improvement loop.
5. Have an independent author write and seal different final tasks across all
   four families.

The result worth having is not that our best agent can write one impressive
vanilla app. It is that a stranger's agent can ship the next one, and another
stranger's agent can change it without paying for the first agent's shortcuts.
