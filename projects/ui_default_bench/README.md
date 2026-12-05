# UI default bench

A study of whether a starter that learns from agent failures lets fresh agents
ship and change browser apps faster than strong React alternatives, with fewer
regressions and a lower runtime cost.

**State: Stage 0, a 12-build screen of the two starters, ran on 2026-12-05.
See the [result](stage0/RESULT.md): both starters passed everything, and the
vanilla builds shipped about a tenth of the JavaScript.** The runtime contract and kernel below are an earlier draft
pilot that nothing runs on.

- [Study protocol](STUDY_PROTOCOL.md): the full plan. Two experiments kept
  apart: one improves the starters, one judges them on sealed work.
- [Runtime contract](CONTRACT.md): the runtime pilot. The question, what every arm shares, the correctness
  gate, scenarios, primary outcomes and the decision rule. Draft, not frozen.
- [contract.json](contract.json): the same sizes, pins and thresholds for the
  harness.
- [Kernel](kernel/): the seeded data, the event feed and the stylesheet that
  every arm uses unmodified.

## Check

```sh
node --test projects/ui_default_bench/kernel/kernel.test.mjs
```

## Order of work

1. Reproduce the earlier Reploid measurement as a separate case study.
2. Stage 0: a 12-build screen on the unmodified starters (inbox and
   spreadsheet), which decides whether to invest further.
3. If it says to advance: a React advocate challenge, then bounded improvement
   rounds that keep only changes that transfer.
4. Freeze the finalists; an independent author seals the final tasks; score once.
