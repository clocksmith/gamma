North-star link: [G4, replace one specialist](../GOALS.md#replace-one-specialist). A win shows which weight changes carry a working LoRA and whether a compact function of the weights can stand in for them.
Headroom check: stock Inkling solves 0 of 16 Hemlock requests and both specialists solve 15. Four examples in the prompt solve all 16, so this task can test the mechanism but cannot qualify a specialty.

# Replace a working LoRA with a function

[ST14](../inkling_warp_v14/README.md#what-the-specialist-contributes) fitted its sine edit to 72 query, key and value updates of the public specialist. Those updates alone solved nothing. This study first finds the updates that matter, then fits functions to those.

These are development runs on 16 known requests. No blind reserve is opened.

## 1. Locate the skill

[locate.py](locate.py) uses two specialists that already work.

- **Compact.** ST14's trained rank-one edit, limited to query, key and value. [It solved 15 of 16](../inkling_warp_v15/HEMLOCK.md). Keep or drop each matrix family, then each block group: stem 0–5, core 6–17, coda 18–23.
- **Public.** The published LoRA without its query, key and value updates, which also solved 15. Keep or drop the attention output updates, the experts, the vocabulary head, the expert input and output matrices, and the experts of each block group.

A group **carries** the skill if it solves at least 12 of 16 alone and at most 3 remain without it. If it solves 12 alone and more than 3 remain without it, the skill has another route. Report every arm.

With the compact edit active, record the input and the edit's output change at all 72 sites on every visit, on the 16 fitting and 4 validation requests.

## 2. Fit functions to the compact edit

Use only the sites that step 1 shows are needed. Every function adds to one column of a pair an amount computed from the other column, so subtracting the same integer undoes it. Fit sine, sine with a phase, cosine, tanh with an offset, arctangent with an offset and one composition. Refit each with the nonlinear term removed, which leaves plain translation. Give every method the same bytes.

**Prediction, written before any fit.** The target is a smooth pattern across rows and columns. A function of the stored weights varies from entry to entry almost like noise. So a sine without a phase should capture little of the target. The others should do well only by flattening toward a constant, which is translation. If so, a function of the weights adds nothing here, and the place to try a compact function is in generating the coefficients.

The prediction fails if a nonlinear function leaves at least 10% less held-out response error than translation at equal bytes. Either way, install the best nonlinear function and translation on stock weights and count complete answers.

## 3. After that

Step 2's details, including sizes, get their own frozen file before the fits run. Any function that survives still has to be tried on a task where examples do not already win.

## Corrections before any scoring

- The public specialist's `only_stem`, `only_core` and `only_coda` arms leave its attention output updates and vocabulary head on. They can show that a block's experts are enough **with those on**, never alone. The `no_experts` arm shows what those solve without any experts. If a block passes this way, rerun it with everything else off before calling it the carrier. [grade.py](grade.py) words the verdicts accordingly.
- Step 2 fits the exact weight change the installed edit makes and scores each function from its packed file. Eight-bit translation can copy the target by construction, so it is a check. The one-bit comparison decides.
- [ST15 already ran](../inkling_warp_v15/BREADTH-A-TABLE.md) some of the compact arms on this same edit: values alone solved 15, the recurrent core 12, and everything outside the core 0. Those arms are repeats here. What each group's removal does, and the stem and coda alone, are new.
- Two groups that each work alone may fail together. ST15's recurrent keys and values solved only 8. [locate_more.py](locate_more.py) therefore tests the value updates split by block: core, stem and core, core and coda, and everything but the core. Step 2 fits the tested compact arm with the fewest packed one-bit bytes among those that keep at least 12 of the edit's own 15 repairs. Ties go to more repairs kept, then more unrelated facts kept. Arms still tied are all fitted and reported. [choose.py](choose.py) applies this.
- The grader refuses a run without a zero exit status, a final complete event, stock weights restored and answers matching the hashes the run recorded. It needs every expected file, locked and present, and reports how many of each specialist's own repairs an arm keeps.
- Step 2's fits use 12 of the 16 recorded training requests. The other four choose the step and the starting point. The four validation requests only score the finished files, so the 10% comparison is not made on inputs that picked the winner. A two-layer smoke test of translation and sine did print validation errors before this split was made. No setting was chosen from them.
- The one nonlinear function compared with translation is the one with the lowest error on the four choosing requests. The fitter records that choice before it computes any validation error, and the 10% rule applies to that function only, at one bit. Every other score is reported as description.
- The four validation requests also chose the checkpoint of the rank-one edit being copied ([ST14](../inkling_warp_v14/README.md)). They are new to the functions, not to the edit, and there are only four. They say little about other requests.
