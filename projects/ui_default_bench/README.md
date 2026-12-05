# UI default bench

A study of whether a starter that learns from agent failures lets fresh agents
ship and change browser apps faster than strong React alternatives, with fewer
regressions and a lower runtime cost.

**State: Stage 0, a 12-build screen of the two starters, ran on 2026-12-05.
See the [result](stage0/RESULT.md): both starters passed everything, and the
vanilla builds shipped about a tenth of the JavaScript.**

- [Study protocol](STUDY_PROTOCOL.md): the full plan. Two experiments kept
  apart: one improves the starters, one judges them on sealed work.
- [Stage 0](stage0/README.md): the briefs, simulators, runner, freeze record
  and result.

An earlier draft runtime pilot (a contract and a shared kernel) was never run
and was removed after Stage 0; it is in the Git history before 2026-12-05.

## Order of work

1. Reproduce the earlier Reploid measurement as a separate case study.
2. Stage 0: a 12-build screen on the unmodified starters (inbox and
   spreadsheet), which decides whether to invest further.
3. If it says to advance: a React advocate challenge, then bounded improvement
   rounds that keep only changes that transfer.
4. Freeze the finalists; an independent author seals the final tasks; score once.
