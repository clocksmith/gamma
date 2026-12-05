# UI default bench

A matched comparison of rendering approaches for one interactive browser app:
direct DOM, React (two arms) and SolidJS. It asks whether React earns its place
as the default for a new app.

**State: draft contract and shared kernel only.** No arm has been built and no
result exists.

- [Contract](CONTRACT.md): the question, what every arm shares, the correctness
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
2. Freeze the contract.
3. Build the arms and run a small calibration.
4. Freeze the scored run, then run it.
