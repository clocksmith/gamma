North-star link: [G4, replace one specialist](../README.md#replace-one-specialist). A win shows a function of the stored weights compressing a working LoRA better than additive edits of the same size.
Headroom check: stock solves 0 of 16 Hemlock requests and the public LoRA's experts 16. Four examples also solve all 16, so this can test the method but never its usefulness. A lead of three repairs is impossible at any size where a rival keeps 13 of 15.

# Draft: the same question on the public LoRA

**On hold. Do not build these files.** [The first check](RESULT.md#the-public-loras-expert-changes-cannot-be-read-off-the-stored-weights) found that stock neurons predict the change no better than shuffled ones, and that experts' changes are nearly unrelated. The 16, 64 and 256 KiB sizes cannot hold even one sign per neuron for every expert. Running all 20 files would mostly measure that. The next plan is under review.

**What to copy: the two input matrices of every expert in the stem and coda.** With every other update off they keep all 15 repairs and 15 of 15 facts. That is 24 matrices per expert, the fewest of any arm that passed, under the rule set before [the pair split](evidence/grade-5.json) and [the last one](evidence/grade-6.json). Either input matrix alone keeps nothing, and neither end of the model works alone, so a method has to get all four parts right together.

**Why a second target.** The compact edit is one shared row vector times one shared column vector, the same form as translation. The public LoRA's updates differ by matrix, so every method has to compress them. They are still additive updates, and nothing guarantees that stock weights predict them.

**These weights are stored in four bits in blocks 0 to 19.** A function of one stored weight is then only a table of 16 numbers. Sine, tanh and the rest are all special cases, so one free table stands in for every one of them there.

**First check, before any file is built.** [experts.py](experts.py) records the LoRA's change on 12 training requests and scores three ideas on four others: rescaling the stock neurons, which is what a change proportional to the stored weights does, the same with neurons shuffled, and one update shared by all experts. If real neurons explain no more than shuffled ones, the function arm has to work without help from that simplest use of the weights, and the additive sizes come from the shared curve.

**Recording.** Only the chosen expert updates are on. Record each projection's inputs and change, and the joint gated output, on identical routed inputs. Report how many experts never appear while fitting.

**Files.** Four packed sizes: 16, 64, 256 and 1,024 KiB, counting masks, scales, indices, dictionaries and undo state. Five methods, each with the same number of choices at every size:

1. Translation, refitted.
2. A shared low-rank dictionary with quantized numbers for each expert.
3. The LoRA itself, sparse and quantized, with bytes given to the experts that matter most in training.
4. The nonlinear function.
5. The same function reading shuffled weight partners.

**Strength.** Every file gets a gain per matrix so its change is as strong as the original on the fitting requests. On the compact edit [that alone](RESCALE.md) took the same 612-byte file from 1 repair to 7.

**Discovery.** Install all 20 on stock weights with no LoRA and show every request. The function earns a confirmation run at one size if it keeps at least 8 of the 15 repairs there, leads both its shuffled twin and the best additive file by three or more, keeps 14 of 15 facts and undoes exactly. It must not trail by three at any other size. Ties go to the smaller size.

**Confirmation.** Those five exact files, once, with no refitting, on at least 32 requests from a separate author.

- **What counts.** A repair is a request stock gets wrong and the public LoRA gets right. Find these before scoring any of the five files. The author groups requests that vary one underlying problem, and each group counts once, kept only if every request in it is kept.
- **Enough cases.** At least 20 separate repairs. With fewer, the author adds requests before any of the five files is scored, or the result is inconclusive.
- **Passing.** The function keeps at least half of them. Against its shuffled twin and against each of the three additive files, the repairs only it keeps outnumber those only the rival keeps by an exact one-sided 5% test. It must pass all four. Facts and undo as above.

**If no size qualifies,** stop using functions of single stored weights at these sizes on this target, and move to functions that generate the edit's coefficients, then to [layer folding](../FOLDING.md). If the rivals already keep 13 of 15 at every size, report a ceiling, not a loss.

This plan came from an eight-turn review loop between the working session and two reviewing sessions on 2026-12-19.
