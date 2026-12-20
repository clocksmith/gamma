North-star link: [G4, replace one specialist](../GOALS.md#replace-one-specialist). A win shows a function of the stored weights compressing a working LoRA better than additive edits of the same size.
Headroom check: stock solves 0 of 16 Hemlock requests and the public LoRA's experts 16. Four examples also solve all 16, so this can test the method but never its usefulness. A lead of three repairs is impossible at any size where a rival keeps 13 of 15.

# Draft: the same question on the public LoRA

**Not frozen.** [The last-blocks split](evidence/grade-3.json) changed the target. The last six blocks' experts keep 0 of the public LoRA's 15 repairs with everything else off, and the other 18 blocks' experts keep 2. All 24 together keep 15, so the skill needs both.

**Which updates to copy.** [One more split](locate_pairs.py) tests what the last blocks need beside them. Fixed before it was run: use the arm with the fewest expert matrices that keeps at least 12 repairs and 14 of 15 facts with attention output and head off. Ties go to more repairs. If none does, copy all 24 blocks' experts, which keep 15. The two arms with attention output or head on only explain the result and cannot be picked.

That rule left a tie. [Both](evidence/grade-5.json) the stem and coda experts (12 blocks, 3 matrices each) and the core and coda input matrices (18 blocks, 2 each) come to 36 matrices per expert and keep all 15 repairs. [One last split](locate_small.py) tries the stem and coda with their input matrices only, then each input matrix alone. Added before running it: the same rule applies across all the arms, and a remaining tie goes to fewer blocks. No further splits after this one.

**Why a second target.** The compact edit is one shared row vector times one shared column vector, the same form as translation. The public LoRA's updates differ by matrix, so every method has to compress them. They are still additive updates, and nothing guarantees that stock weights predict them.

**Recording.** Only the chosen expert updates are on. Record each projection's inputs and change, and the joint gated output, on identical routed inputs. Report how many experts never appear while fitting.

**Files.** Four packed sizes: 16, 64, 256 and 1,024 KiB, counting masks, scales, indices, dictionaries and undo state. Five methods, each with the same number of choices at every size:

1. Translation, refitted.
2. A shared low-rank dictionary with quantized numbers for each expert.
3. The LoRA itself, sparse and quantized, with bytes given to the experts that matter most in training.
4. The nonlinear function.
5. The same function reading shuffled weight partners.

**Discovery.** Install all 20 on stock weights with no LoRA and show every request. The function earns a confirmation run at one size if it keeps at least 8 of the 15 repairs there, leads both its shuffled twin and the best additive file by three or more, keeps 14 of 15 facts and undoes exactly. It must not trail by three at any other size. Ties go to the smaller size.

**Confirmation.** Those five exact files, once, with no refitting, on at least 32 requests from a separate author.

- **What counts.** A repair is a request stock gets wrong and the public LoRA gets right. Find these before scoring any of the five files. The author groups requests that vary one underlying problem, and each group counts once, kept only if every request in it is kept.
- **Enough cases.** At least 20 separate repairs. With fewer, the author adds requests before any of the five files is scored, or the result is inconclusive.
- **Passing.** The function keeps at least half of them. Against its shuffled twin and against each of the three additive files, the repairs only it keeps outnumber those only the rival keeps by an exact one-sided 5% test. It must pass all four. Facts and undo as above.

**If no size qualifies,** stop using functions of single stored weights at these sizes on this target, and move to functions that generate the edit's coefficients, then to [layer folding](../FOLDING.md). If the rivals already keep 13 of 15 at every size, report a ceiling, not a loss.

This plan came from an eight-turn review loop between the working session and two reviewing sessions on 2026-12-19.
