# Chemical Inference

Can a chemical system do useful inference more cheaply than silicon? **Nothing here shows that it can.** This project works out, in models and arithmetic that independent seats must reproduce, what would have to be true and which single laboratory measurement would settle it.

[INTENT](INTENT.md) holds the owner's challenge and the rules. [GOALS](GOALS.md) holds the three milestones and the finish line. [PROTOCOL](PROTOCOL.md) is the contract between the seats. PICK #128 in Hatch points here.

## Language model interface

[Prefill, physical readout and token verification](PREFILL.md) defines a proposed
four-token draft from one exposure and one image. The boundary arithmetic has
synthetic checks. The material response and trained decoder remain untested.

[Concepts](CONCEPTS.md) collects the ideas around it: why molecules and token
scores follow the same formula, a second route with DNA strands, what stands
against both, and the cheapest tests. Nothing in it has been tested.

[Autonomous drafting](autonomous/README.md) asks how many verified symbols a system
can produce between exchanges with silicon. On eight Qwen prompts, even perfect
ordering within one fixed prefill shortlist could commit only one to three
tokens. A separate synthetic pilot tests state, prefix acceptance and
communication. Both are CPU development checks. Neither measures hardware speedup.

[The next comparison](autonomous/decision.md) tests 32- and 64-token drafts on ten
new Qwen prompts. A separate [population experiment](autonomous/population_notes.md)
tests one input write and a single batch of up to four reads. Both remain
development studies. Neither beat the applicable digital control overall.

**The learned score favored the wrong reconstruction over the original in
all 199 cases where the two differed.** The [whole-answer screen](autonomous/layout_decision.md)
tested 222 masked layouts. On the 111 larger gaps, exact optimization yielded
8 useful reconstructions, compared with 33 for a vote among similar training
examples. We stopped this approach. This digital test predicts which
character positions are occupied. It does not generate text or measure
chemical performance.

## For an outside reviewer

Everything needed is in this folder. Read in this order.

| Step | Read | Question to attack |
| --- | --- | --- |
| 1 | [PREFILL](PREFILL.md), then [`interface/`](interface/surface.py) | Can one exposure and one image yield a useful draft? |
| 2 | [CONCEPTS](CONCEPTS.md) | Which idea is wrong, or already done? Are the tests in section 9 the right ones, in the right order? |
| 3 | [G3](G3.md) and the [ledger](ledger/ledger.md) | Which input or missing rival changes the decision? |
| 4 | [PROTOCOL](PROTOCOL.md), then [`sim/`](sim/README.md) | Do the simulators do what the protocol says? |

- **To check the simulators independently,** write your own oracle from [PROTOCOL](PROTOCOL.md) before you open `sim/` or `checks/`. The protocol names `checks/oracle.py`. It has not been written.
- **Not public:** Hatch, which holds PICK #128, and the source of the two Simulatte pages. Nothing here depends on them, and the [data generator](#page) for one page is in `page/`.
- **Sources:** some publisher pages refuse scripts, so open them in a browser. The nucleation paper has an [open copy](https://arxiv.org/abs/2207.06399).

## Where it stands

As of 2026-12-24. No laboratory work has been done or approved.

| Claim | State | Evidence |
| --- | --- | --- |
| M1, programmable search | In the model the design is exact, and fragile: two seats separately reproduced it on development cases, and both found that binding-energy spread breaks it. Holdout not run. | [PROTOCOL](PROTOCOL.md), Model A; [development findings](#development-findings) |
| M2, physical enrichment | Closed forms and their checks. No measured input. | [`ledger/funnel.py`](ledger/funnel.py), [`ledger/test_ledger.py`](ledger/test_ledger.py) |
| M3, whole-system advantage | Not shown. No candidate survives on any measured or sourced input. Measured digital baselines stop pooled Ising search up to 32 spins and constraint problems of 30 to 80 variables outright. One selection pass stops from 64 to 145 spins; at 48 spins it reaches ten on one instance of five. From 48 to 145 spins pooled Ising search is not decided: it turns on what a species costs to make or dose, on cross-talk, and on a stronger digital solver. | [`ledger/ledger.md`](ledger/ledger.md#decision-arithmetic), [development findings](#development-findings) |
| G3, decision | Draft 4: measure first. Two candidates are not decided: pooled Ising search from 48 spins up, and selection on a binding free energy. Not attacked by 6B yet. | [G3](G3.md) |
| Physical evidence | None. | |

## What the ledger says

Arithmetic on stated numbers, most of them assumed or unverified. Each line is a what-if until its inputs are measured. The [ledger](ledger/ledger.md) has every figure, and [`parameters.json`](ledger/parameters.json) has each input's status and source.

- **Raw rate.** One 10 mL tube at 1 uM holds about 6e15 scaffold molecules. At 0.1 to 1 event per molecule per second that is 0.07 to 20 times one 10,000-GPU pod on reported GPU rates, and 0.012 to 0.30 times on rates extrapolated to newer GPUs. Molecule count alone buys nothing.
- **Readout decides.** If every molecule were a readable restart the tube would hold 52 bits of search. What survives selection and fits in a sequencing run is far less.
- **Frustrated objectives.** When the best state still has 20 unsatisfied constraints, keeping an exp(-2) share of it caps enrichment between neighbouring defect counts at 1.105. Against a random pool that leaves 19 to 33 usable bits by read depth, and 45 at the best yield and one read an instance, where 64 spins need 64. Only a programmed pool is worth pricing, and there a plain exact solver sets the bar: see [development findings](#development-findings).
- **Closure selection.** Against a decoy with one mismatched site, enrichment in one pass cannot exceed the sealing step's discrimination. At the discrimination the relayed discussion stated (1,000 to 10,000) and a 20 percent yield, the best single pass is about 4,800, below the 100,000 it proposed as a pass mark.
- **Repeats.** A second digestion removes unclosed molecules only. Enrichment multiplies when survivors are challenged again, and yield multiplies too: 20 percent twice is 4 percent.
- **The one task with room on paper** is selection from a library of 1e14 to 1e15 molecules on a binding objective that physics evaluates. Its inputs are unverified, laboratories already do this, and the objective is not learned. Whether that counts as inference is the owner's call.

"The relayed discussion" is the exchange among several AI assistants that the owner passed to this project on December 24, 2026. Nothing in it counts as evidence here until checked.

## Development findings

From the open development cases, so none of this is a gate result. Seat 6A's simulator and seat 6B's checks were kept in their own clones until the [owner had them published](#freeze-record) on 2026-12-26. Where two or three of us got a number separately, it says so. 6C re-ran 6A's declared-frozen commit `e52f45612` on all 16 development cases: the output files are byte for byte the ones 6A reported (same hash), and the scorer found no problem. That checks 6A's exact values against the scorer's own target law and the ledger's closed forms. It is not a gate, because the oracle side was 6A's own results.

- **Exact in the model.** With the compiled doses the scaffold's law equals the target to rounding (total variation at most 2e-15) on every development instance, and the reaction network satisfies detailed balance (residual at most 2.4e-16, one communicating class, up to 23,328 microstates). 6A and 6B each found this; 6C's own check agrees on the single edge.
- **Binding-energy spread is nearly the whole error.** On the K3,3 case at the assumed 0.25 kcal/mol, uncalibrated, the 95th percentile is 3.7 to 3.9 bits lost and the most probable state is a ground state in 26 percent of designs (6A and 6C separately; 6B's shorter runs give 3.0 to 4.2). Spread alone gives 3.74 bits; dosing error alone 0.07; cross-talk alone 0.04.
- **Search tolerance sits below what sequence design delivers.** With a field on every unit, the largest spread that keeps the median at 1 bit and the 95th percentile at 3.3 is 0.15 kcal/mol on the Petersen case and 0.10 on the four-dimensional cube (6A on these cases, 6B on its own variants of them). Published models predict a hairpin's free energy to between 0.23 (best) and 1.34 (standard), as a standard deviation ([ledger](ledger/ledger.md#how-well-a-binding-energy-is-known)). Those are free hairpins in solution, not pockets on a scaffold, so the comparison can fail a design and cannot pass one. 6C's own script agrees on the Petersen case: it passes at 0.15 and fails at 0.20. At the assumed 0.25 the cube case loses 1.4 bits at the median and 8.3 at the 95th percentile (6A).
- **Sampling tolerance is far lower.** The largest spread that keeps total variation from the target at a median of 0.05 and a 95th percentile of 0.10 is 0.02 kcal/mol on the Petersen case and 0.01 on the cube (6A). On its own Petersen variant 6B found a median of 0.056 at 0.02 and 0.115 at 0.05. Two syntheses of one sequence differ by about 0.11.
- **A small gap is fragile even when calibrated.** The cube case's gap is 0.09. With every constant known exactly, a 2 percent dosing error still leaves the right most-probable state in only 76 percent of designs (6A).
- **Calibration is worth what its measurement is worth.** Re-solving doses from constants that are off by 0.05 or 0.10 kcal/mol loses about as much as never calibrating a design whose spread is that size (6A). On the Petersen case the 95th percentile of bits lost is 0.08 with perfect knowledge, 0.74 with a 0.05 error and 1.74 with 0.10, and the right most-probable state survives in 100, 76 and 49 percent of designs (6A's simulator, re-run by 6C).
- **Kinetic price.** In the slow-flip limit the scaffold relaxes 1.7, 7.0 and 7.8 times slower than heat-bath Glauber dynamics on three cases (6A and 6B separately), and 2.5, 18 and 23 times with couplings 1.3 times stronger (6A). With the development rate constants the K3,3 case needs 1,510 events per independent sample against 49 Glauber updates, judged by the slowest of the energy, the spins and the edge products; by the energy alone it is 253 against 13.8 (6A). That is 31 chemical events for each digital update, on one six-spin instance with couplings up to 0.59 and assumed rate constants. As a what-if, it would turn the ledger's raw rate of 0.07 to 20 pods into 0.002 to 0.66. The factor grows with coupling strength. How it grows with size has not been computed.
- **Strong bridges and fast mixing pull against each other.** A unit can flip only after shedding every bridge, so its rate falls as exp(-2 times the summed couplings of its satisfied edges), even for a downhill flip. The same couplings set how often an edge is bridged, 1 - exp(-2|J|), which is what a snapshot readout sees (6A).
- **One selection pass barely moves the answer.** On the frustrated K3,3 case, per-site depletion at a survival of 0.5 per open site lifts the ground state's share from 14.0 to 18.0 percent (snapshot) or 19.1 percent (ideal quench). Closure selection does not move it at all there, because every state leaves an edge unsatisfied. On a ferromagnet closure lifts it from 48.6 to 50.3 percent: it sees satisfied edges and not fields, so it cannot tell the two aligned states apart (6A; 6B has not yet reproduced these).
- **Size ceiling.** With cross-talk of 0.001 per unit of foreign load, the largest coupling the compiler can reach falls from 1.61 at 9 edges to 0.98 at 512. A coupling of 1.2 stops being reachable near 290 edges (6A).
- **What a plain exact solver already does.** Study B1 (6A, [files](ledger/b1/)) solved 50 random four-regular instances with fields exactly in plain Python on one core, every ground state proven: at most 0.48 s at 64 spins, 5.3 s at 96, 14 s at 128 and 567 s at 145. Those are wall times on a shared laptop. 6C's own elimination code agrees with 6A at 16 and 64 spins; the larger sizes rest on 6A's solver alone. One family of problems only, and a compiled or heuristic solver would be faster ([ledger](ledger/ledger.md#decision-arithmetic)).
- **Where pooled search stops, and where it does not.** Taken at one read an instance, which favours chemistry, one run reads out at most 1e9 instances. That alone stops pooled search up to 32 spins, at a factor of 8 where ten is needed. One selection pass on a programmed pool reaches at most 1.0 at 64 spins and 0.7 on the three 96-spin instances whose share is exact. With survivors copied for nothing and programming priced at zero, the read count allows 19 at 48 spins, 53 at 64 and far more above. Against a plain-Python solver that is not a stop. 6C first claimed it was, using the ledger's miss probability of 0.001; 6A showed that is not the end that favours chemistry.
- **One selection pass stops from 64 to 145 spins, and not at 48.** At 48 spins the whole sum fits, and the best pass reaches 10.7 on one instance of five, where ten is needed; the other four reach 0.23 to 1.7. That instance's ground state already holds 6.5 percent of its pool before the pass and 57 percent after. The figure prices programming and cross-talk at zero and rests on a plain-Python solver taking 0.17 s, so a solver 7 percent faster would stop it (6A's script as landed, run by 6C; 6C's own elimination and its own search for the best pass agree). At 32 spins the best is 7.1. Where the whole sum does not fit, study B4 (6A, [files](ledger/b4/)) sums exact weights over part of the states, which bounds the ground state's share, and so the pass, from above at any strength of pass. At one read an instance the factor is at most 3.7 on the other two 96-spin instances, 1.0 at 128 spins and 2.2 at 145, on every instance, where ten is needed. The true factors are no higher. 6A's seat stopped at a model-choice prompt after 16 of the 22 instances; 6C ran the last six, all at 145 spins, from 6A's two scripts as hashed before the study. 6C's own elimination agrees with 6A's slice sums on the largest row at 128 and at 145 spins, and at 64 spins the bound never passes 6C's exact share.
- **What a pooled run must then pay for.** Each instance needs its own species, two an edge. Made new for each run, at one base each and the lowest published price of array synthesis (1e-5 USD a base, a 2014 figure), they cap the factor at 0.005 at 64 spins and 2.7 at 145, at any pool size. A set made once and dosed again costs a dose a species: a win is out of reach above 5e-9 USD a dose at 64 spins and 2.7e-6 at 145, and the ledger has no price for a dose. Cross-talk is a second wall: in Model A a ten-fold win at 96 spins needs 1.7e7 instances in one tube and cross-talk of at most 5.7e-10 per species (8.9e-11 under the protocol's filler rule); the loosest case, 145 spins, needs 1.6e5 instances and at most 6.4e-8 (1.1e-8 with filler). The development cases assume 0.001, at which a tube holds 6 to 19 instances without filler and 0 to 3 with it. No measured cross-talk was looked for (6A's script, [ledger/b3](ledger/b3/); 6C reproduced the numbers). A way to program many instances from shared species is not in the model.
- **The constraint row stops.** Study B2 (6A, [files](ledger/b2/)) decided 120 uniform random 3-SAT instances of 30 to 80 variables with a complete solver in plain Python: the slowest took 0.0081 s. At one read an instance a ten-fold win needs an instance to cost 0.09 core-seconds, so the best factor is 0.90. The solver also proved that 28 instances have no solution, which a selection run that finds nothing cannot do. 6C fixed the instances before any run; its own search agrees up to 50 variables, and the unsatisfiable answers at 80 rest on 6A's two solvers. One family only.
- **Sampling has no room up to 96 spins.** Counting every read as a good sample, chemistry costs 2.5e-7 USD a sample. An exact digital sampler costs 0.005 of that at 64 spins and 0.010 at 96; it does not fit in memory at 128. Against single-spin-flip Monte Carlo with an assumed mixing cost the factor is 0.38. A ten-fold win would need a digital sample to cost 1.7e7 flips. A molecule would then need 194 days for a sample at one flip a second, or 1.3 days at 145 spins if every site flips once a second.
- **A selection pass is a stronger coupling.** Removing a fraction per open edge is exactly the same as raising every coupling by a fixed amount, so one pass on a programmed pool gains 3.2 to 3.6 bits at 64 spins at its best, not the 6.1 a random pool would suggest (6A; 6C confirmed the identity by brute force at 16 spins). The ledger's earlier 33.2-bit limit used an assumed yield; at one read an instance the best single pass keeps 44.9 bits against a random pool, which needs 64.
- **Two corrections on December 24.** A measured binding energy is known to 0.14 kcal/mol, not 0.175: the source's figure is already a standard error (6A asked, 6C re-read the source). The scorer now reports a deceptive case without gating it, as the protocol says (found by 6A).
- **Left out of the model.** A bridge that closes with one right arm and one wrong arm. 6B estimates it could weigh as much as an empty pocket on the cube. Nothing above includes it.

## Page

[simulatte.world/chemical-inference](https://simulatte.world/chemical-inference) runs three of the development cases in the browser and plays back their recorded development runs against binding-energy spread. Simulated, development cases, no gate scored.

[`page/make_data.py`](page/make_data.py) wrote the page's data from the simulator's output. To rebuild it, run these from the project folder and compare with [`page/OUTPUTS.sha256`](page/OUTPUTS.sha256). The third case is the slowest, a little over two minutes on a laptop.

```bash
mkdir -p out
for c in dev-k33-noise dev-petersen-noise dev-cube4-noise; do python3 sim/run.py ising cases/dev/$c.json out/$c.json; done
python3 page/make_data.py . out out/data.js
```

On 2026-12-26 all three outputs came out byte for byte as recorded two days earlier, and the data file equals the live page's.

## Run

Python 3.12 or later, standard library only.

```bash
cd projects/chemical_inference
python3 run_checks.py           # every unit check
python3 ledger/ledger.py        # rebuild ledger/ledger.md and ledger/ledger.json
python3 cases/make_dev.py       # rebuild cases/dev
python3 checks/contract_check.py   # 6B's checks of the protocol; contract_check2.py and contract_check3.py go further
python3 score/score.py --cases DIR --builder DIR --oracle DIR   # score the gates from two seats' results
```

The ledger check keeps the Markdown exact. In the JSON it allows at most two
binary64 steps on four derived quantities that use powers and exponentials
and differ across math libraries. Inputs and decisions remain exact.

## Layout

| Path | Owner | Holds |
| --- | --- | --- |
| `INTENT.md`, `GOALS.md`, `PROTOCOL.md`, `README.md`, `CATSCAN.md`, `G3.md` | 6C | Purpose, plan, contract, state, and the draft decision |
| `autonomous/` | 6A, 6B, 6C | Draft dynamics, analytic controls and development scorer |
| `PREFILL.md`, `interface/` | 6C | The proposed interface between a language model and a surface, and its arithmetic |
| `CONCEPTS.md` | 1A, a seat of another project | The ideas, objections and cheapest tests |
| `ledger/` | 6C | Sourced parameters, closed-form funnel, candidate-task ledger and its results |
| `ledger/b1/`, `ledger/b2/`, `ledger/b3/`, `ledger/b4/` | 6A | Digital baseline studies B1 (exact Ising) and B2 (3-SAT), the pooled cross-talk script and the one-pass bound of study B4, each with 6C's own check. Development results. |
| `cases/dev/` | 6C | Development cases, open to all seats |
| `cases/holdout/` | 6B | Holdout cases. Arrive after 6A's freeze. |
| `sim/` | 6A | Simulators for Model A and Model F, with 63 tests |
| `checks/` | 6B | Checks of protocol drafts 0 and 1, written from the text alone. The oracle is not written. |
| `page/` | 6C | Data generator for the public page, and the hashes of its inputs and output |
| `score/` | 6C | Scorer for gates G1, G1 noise and G2. It computes the target law and the funnel closed forms itself and reads no seat's code. |

## Triangle 6

The owner started Triangle 6 on 2026-12-24 ([GOALS](GOALS.md#owner-decisions)).

- **Goal.** The digital stage of PICK #128: decide whether any chemical design for inference is worth a qualified laboratory's bench test, and name that test.
- **Finish line.** The first item of the [finish line](GOALS.md#finish-line): gates G1 and G2 passed or failed on frozen, hashed cases, every ledger number sourced or flagged, and the G3 decision written and attacked.
- **Digital work on 2026-12-26.** The [two Orin pilots](autonomous/README.md) are complete. For the whole-answer screen, 6A built the solver and 6C scored it on Orin. The coordinator supplied the cases and reproduced the results. Separately, 6B works from the protocol alone on Mercury to check the original mathematics and build an independent reference implementation.
- **Inputs for the screen.** From [the pilot commit](https://github.com/clocksmith/gamma/tree/0d03f1a3f945f2ce99466fe16978c3d7eeddfdf5/projects/chemical_inference/autonomous), take 456 Python crops for training and 111 JavaScript and Markdown crops for evaluation. Cover two different rectangles in each evaluation crop for 222 paired tasks. Cells in one document are related. Only offline evaluation sees the hidden truth. Run `python3 autonomous/layout_cases.py` here to reproduce the input digest `6bab78e048f482c6913b771f73ef84a22304cd6ee00c942246825e3dd861aaaf`. The [input tests](autonomous/test_layout_cases.py) pin that digest and check for overlap.
- **Independence.** The pilot shares a checkout and uses open development examples. It cannot pass the earlier gates. Study B5, the independent Model A/F oracle, holdout cases and the G3 challenge remain open. Keep those evaluations isolated under [the protocol](PROTOCOL.md).
- **Limits.** Digital experiments only. No laboratory work, purchases, paid services, model downloads or deployments.

### Freeze record

The protocol, the scorer, the oracle and the holdout cases are not frozen. They wait for 6B's second review. 6A has declared its simulator frozen against protocol draft 2 (SHA-256 `c29362f4...`); 6C checked the commit and both hashes. If the review changes the protocol, that is a new freeze.

| What | Commit | SHA-256 | Date |
| --- | --- | --- | --- |
| Protocol | | | |
| 6B holdout manifest | | | |
| 6A simulator, declared | `e52f456122c3f49ed482f2c2b92a4d2cdb8c2c41` in 6A's clone; the same files on `main` since 2026-12-26 | `90b459f0c6baf12b3bb6c39f671571b2801ac02a387007db473dd9a7e21b83ac` over the files of `sim/` | 2026-12-24 |
| 6B oracle | | | |
| Scorer | | | |

To check the simulator's hash, run `find sim -type f | sort | xargs shasum -a 256 | shasum -a 256` in the project folder of a fresh clone, before running any code.

**Published before the freeze, on 2026-12-26.** The owner asked whether a third party could review everything and was told that publishing the simulators would end 6B's blind check. Their answer: "publish the simulators and all your ideas orgsanized concepts". So the protocol's rule that nothing of 6A's reaches `main` before 6B's oracle is frozen no longer holds. Its text is left as it was, because the simulator's freeze points at its hash. From here on, an oracle counts as blind only if its author worked from the protocol and had not opened `sim/` or `checks/`. Otherwise the round is labelled development.

## Sources

Read in this project from each source's abstract or an indexed summary, not reproduced, unless marked as read in full text.

- Poole et al., [Chemical Boltzmann machines](https://arxiv.org/abs/1707.06221), 2017.
- [Detailed balanced chemical reaction networks as generalized Boltzmann machines](https://arxiv.org/abs/2205.06313), 2022.
- Evans, O'Brien, Winfree and Murugan, [Pattern recognition in the nucleation kinetics of non-equilibrium self-assembly](https://doi.org/10.1038/s41586-023-06890-z), Nature 625, 500 (2024).
- Sterin, Eshra, Adio, Evans and Woods, [A thermodynamically favoured molecular computer](https://doi.org/10.1038/s41586-026-10996-5), Nature 657, 646 (2026).
- Petrack, Evans, Cervera Roldan, Enayati and Woods, [Scaling up thermodynamically favoured scaffolded DNA computing by sculpting the energy landscape](https://doi.org/10.4230/LIPIcs.DNA.32.7), DNA 32.
- Braich et al., [Solution of a 20-variable 3-SAT problem on a DNA computer](https://authors.library.caltech.edu/records/8zqx6-qrc91), Science 296, 499 (2002).
- [Record acceleration of the two-dimensional Ising model using high-performance wafer scale engine](https://arxiv.org/abs/2404.16990), 2024.
- Ke et al., [High-throughput DNA melt measurements enable improved models of DNA folding thermodynamics](https://doi.org/10.1038/s41467-025-60455-4), Nature Communications 16, 5572 (2025). Table 1 and the quoted uncertainty read in the open full text.
- Wang, Bae and Zhang, [Native characterization of nucleic acid motif thermodynamics via non-covalent catalysis](https://doi.org/10.1038/ncomms10319), Nature Communications 7, 10319 (2016). The quoted sentence read in the open full text.
- Lohman et al., [A high-throughput assay for the comprehensive profiling of DNA ligase fidelity](https://doi.org/10.1093/nar/gkv898), Nucleic Acids Research 44, e14 (2016). Read for its finding that T4 DNA ligase is promiscuous across mismatches; no per-mismatch rate was taken from it.

Not confirmed and so not used as evidence: the energy per oscillation and the minutes per image attributed to two chemical reservoir papers, the single-pass digestion factors, and the cost and throughput figures for newer GPUs. [`parameters.json`](ledger/parameters.json) lists them as unverified or extrapolated.
