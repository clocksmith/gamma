North-star link: [G4, replace one specialist](../GOALS.md#replace-one-specialist). A win shows a function of the stored weights standing in for a working LoRA better than plain translation of the same size.
Headroom check: stock solves 0 of 16 and the compact edit 15. Four examples solve all 16, and ST15 already has a [496-byte edit](../inkling_warp_v15/BITS-RESULT.md) that solved 12, 14 and 15 across three training orders. Small size alone is not a result.

# Step 2, frozen before any split output was scored

**Target.** The updates [choose.py](choose.py) picks from the graded split. If it picks more than one set, each gets its own fit. If it picks none, fit all values, which [kept 14 of 15 repairs in ST15](../inkling_warp_v15/BREADTH-A-TABLE.md).

**Fits.** `fit.sh` with its defaults: all ten functions, one and eight bits, both starting points, 300 steps. No search beyond that.

**Installs.** Three files, on stock weights with no LoRA loaded: one-bit translation, the recorded one-bit nonlinear winner, and eight-bit translation as a check on the method. Outputs are locked and pushed before grading.

## Three separate questions

| Question | Passes if |
| --- | --- |
| Is it a better approximation? | The nonlinear winner leaves at least 10% less layer error than one-bit translation on the validation requests. |
| Is it a better replacement? | Installed, the winner keeps more of the edit's 15 repairs than one-bit translation at the same size. It also keeps at least 14 of 15 unrelated facts, and undo restores every weight. |
| Is it useful? | Not tested here. That needs fresh blind work, full lifecycle cost and the strongest rivals, cached examples included. |

A lead of one or two repairs on 16 requests is a reason to repeat with new requests, not a finding. Report new passes separately from kept repairs, since a better score is not better copying.

Each of the first two questions has three outcomes. The nonlinear winner **wins** if it passes. Translation **wins** by the same margin the other way: at least 10% less layer error than the nonlinear winner, or more repairs kept with the facts and undo intact. Anything else is **inconclusive**, such as 7% less error with equal repairs.

One-bit translation keeping 13 or more of the 15 repairs leaves the nonlinear function a lead of two at most, so Hemlock could then only give a reason to repeat.

If translation wins both questions, the prediction in [the plan](PLAN.md) holds for this edit: a function of the stored weights does not add anything, and the next place to try a compact function is in generating the coefficients.
