# UI default bench

A study of whether a starter that learns from agent failures lets fresh agents
ship and change browser apps faster than strong React alternatives, with fewer
regressions and a lower runtime cost.

**State: plan, draft runtime contract and shared kernel only.** No arm has been
built and no result exists.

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
2. Write the app briefs and scoring rules.
3. Run the development pilots on the support inbox and the pickup desk.
4. Improve the starters in bounded rounds, keeping only changes that transfer.
5. Freeze the finalists; an independent author seals the final tasks; score once.
