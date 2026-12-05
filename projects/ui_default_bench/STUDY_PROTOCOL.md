# Starter study: protocol

**Status: plan recorded 2026-12-04. Nothing in this file has been run, and
nothing is frozen.** This is the owner's brief for the study. The
[runtime contract](CONTRACT.md) is its runtime pilot.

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

- The streaming workbench in the [runtime contract](CONTRACT.md) is a runtime
  pilot.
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

1. **Pin V0 and R0.**
2. **Development pilot.** Two small app briefs, several fresh runs per stack.
   Record where agents get stuck, what they duplicate, what reviewers have to
   explain, and what breaks on the next change. Keep the failed runs. The pilot
   sizes the study; it proves nothing.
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
  regressions and timed human review to acceptance. A second change lands on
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

This study can show which starter works better with agents. Claiming that
agents changed which starter wins needs a comparable human-only arm. That arm
does not block the first paper.

## First moves

1. Keep the current runtime harness.
2. Write the app briefs and scoring rules before building more arms.
3. Use the support inbox and the pickup desk as development pilots.
4. Have an independent author write and seal different final tasks across all
   four families.

The result worth having is not that our best agent can write one impressive
vanilla app. It is that a stranger's agent can ship the next one, and another
stranger's agent can change it without paying for the first agent's shortcuts.
