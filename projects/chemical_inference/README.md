# Chemical Inference

Can a chemical system do useful inference more cheaply than silicon? **Nothing here shows that it can.** This project works out, in models and arithmetic that independent seats must reproduce, what would have to be true and which single laboratory measurement would settle it.

[INTENT](INTENT.doc.jsonl) holds the owner's challenge and the rules. [GOALS](#project-goals) holds the three milestones and the finish line. [PROTOCOL](PROTOCOL.doc.jsonl) is the contract between the seats. PICK #128 in Hatch points here.

## Language model interface

[Prefill, physical readout and token verification](PREFILL.doc.jsonl) defines a proposed
four-token draft from one exposure and one image. The boundary arithmetic has
synthetic checks. The material response and trained decoder remain untested.

[Concepts](CONCEPTS.doc.jsonl) collects the ideas around it: why molecules and token
scores follow the same formula, a second route with DNA strands, what stands
against both, and the cheapest tests. Nothing in it has been tested.

[Autonomous drafting](autonomous/README.md) asks how many verified symbols a system
can produce between exchanges with silicon. On eight Qwen prompts, even perfect
ordering within one fixed prefill shortlist could commit only one to three
tokens. A separate synthetic pilot tests state, prefix acceptance and
communication. Both are CPU development checks. Neither measures hardware speedup.

[The next comparison](autonomous/decision.doc.jsonl) tests 32- and 64-token drafts on ten
new Qwen prompts. A separate [population experiment](autonomous/population_notes.doc.jsonl)
tests one input write and a single batch of up to four reads. Both remain
development studies. Neither beat the applicable digital control overall.

**The learned score favored the wrong reconstruction over the original in
all 199 cases where the two differed.** The [whole-answer screen](autonomous/layout_decision.doc.jsonl)
tested 222 masked layouts. On the 111 larger gaps, exact optimization yielded
8 useful reconstructions, compared with 33 for a vote among similar training
examples. We stopped this approach. This digital test predicts which
character positions are occupied. It does not generate text or measure
chemical performance.

## For an outside reviewer

Everything needed is in this folder. Read in this order.

| Step | Read | Question to attack |
| --- | --- | --- |
| 1 | [PREFILL](PREFILL.doc.jsonl), then [`interface/`](interface/surface.py) | Can one exposure and one image yield a useful draft? |
| 2 | [CONCEPTS](CONCEPTS.doc.jsonl) | Which idea is wrong, or already done? Are the tests in section 9 the right ones, in the right order? |
| 3 | [G3](G3.doc.jsonl) and the [ledger](ledger/ledger.doc.jsonl) | Which input or missing rival changes the decision? |
| 4 | [PROTOCOL](PROTOCOL.doc.jsonl), then [`sim/`](sim/README.md) | Do the simulators do what the protocol says? |

- **To check the simulators independently,** write your own oracle from [PROTOCOL](PROTOCOL.doc.jsonl) before you open `sim/` or `checks/`. Afterwards compare the [reference implementation](checks/oracle.py) and [draft 2 review](checks/blind_review.doc.jsonl).
- **Not public:** Hatch, which holds PICK #128, and the source of the two Simulatte pages. Nothing here depends on them, and the [data generator](#page) for one page is in `page/`.
- **Sources:** some publisher pages refuse scripts, so open them in a browser. The nucleation paper has an [open copy](https://arxiv.org/abs/2207.06399).

## Where it stands

Updated 2026-12-26. No laboratory work has been done or approved.

| Claim | State | Evidence |
| --- | --- | --- |
| M1, programmable search | In the model the design is exact, and fragile: two seats separately reproduced it on development cases, and both found that binding-energy spread breaks it. Holdout not run. | [PROTOCOL](PROTOCOL.doc.jsonl), Model A; [development findings](#development-findings) |
| M2, physical enrichment | Closed forms and their checks. No measured input. | [`ledger/funnel.py`](ledger/funnel.py), [`ledger/test_ledger.py`](ledger/test_ledger.py) |
| M3, whole-system advantage | No advantage demonstrated. The tested batched digital baseline rules out a tenfold win under the read-count assumptions through 64 spins. Larger pooled runs with copied survivors remain open. | [B5](ledger/b5/decision.doc.jsonl), [cost arithmetic](G3.doc.jsonl#what-decides-pooled-ising-search-from-48-spins-up) |
| G3, decision | Draft 5 calls for measurement first. Pooled search with reuse at larger sizes and the eligibility of physical binding objectives remain open. An independent challenge is due. | [G3](G3.doc.jsonl) |
| Physical evidence | None. | |

## What the ledger says

Arithmetic on stated numbers, most of them assumed or unverified. Each line is a what-if until its inputs are measured. The [ledger](ledger/ledger.doc.jsonl) has every figure, and [`parameters.json`](ledger/parameters.json) has each input's status and source.

- **Raw rate.** One 10 mL tube at 1 uM holds about 6e15 scaffold molecules. At 0.1 to 1 event per molecule per second that is 0.07 to 20 times one 10,000-GPU pod on reported GPU rates, and 0.012 to 0.30 times on rates extrapolated to newer GPUs. Molecule count alone buys nothing.
- **Readout decides.** If every molecule were a readable restart the tube would hold 52 bits of search. What survives selection and fits in a sequencing run is far less.
- **Frustrated objectives.** When the best state still has 20 unsatisfied constraints, keeping an exp(-2) share of it caps enrichment between neighbouring defect counts at 1.105. Against a random pool that leaves 19 to 33 usable bits by read depth, and 45 at the best yield and one read an instance, where 64 spins need 64. Only a programmed pool is worth pricing, and there a plain exact solver sets the bar: see [development findings](#development-findings).
- **Closure selection.** Against a decoy with one mismatched site, enrichment in one pass cannot exceed the sealing step's discrimination. At the discrimination the relayed discussion stated (1,000 to 10,000) and a 20 percent yield, the best single pass is about 4,800, below the 100,000 it proposed as a pass mark.
- **Repeats.** A second digestion removes unclosed molecules only. Enrichment multiplies when survivors are challenged again, and yield multiplies too: 20 percent twice is 4 percent.
- **The one task with room on paper** is selection from a library of 1e14 to 1e15 molecules on a binding objective that physics evaluates. Its inputs are unverified, laboratories already do this, and the objective is not learned. Whether that counts as inference is the owner's call.

"The relayed discussion" is the exchange among several AI assistants that the owner passed to this project on December 24, 2026. Nothing in it counts as evidence here until checked.

## Development findings

**The simulator and the independent reference passed the comparison checks on all 16 public cases.** The largest per-state probability difference across the six Ising cases was below 7 × 10⁻¹⁶. The [results](checks/development.json) also record a failed uncalibrated noise screen. On the tested grid the worst sampling and search tolerances were 0.01 and 0.10 kcal/mol. The sweep includes dosing error. The ledger’s lower estimate for design spread was about 0.23 kcal/mol.

The reference author on Mercury reports working from [draft 2](PROTOCOL.doc.jsonl) without consulting the simulator or earlier checks. The coordinator ran both implementations on Mars with Python 3.12.8 after receiving the source hashes. The [33 reference tests](checks/test_oracle.py) passed there. The Mercury checkout was shared, the cases public and the protocol unfrozen. This is development evidence only. The [review](checks/blind_review.doc.jsonl) lists the outstanding issues. The earlier check used the simulator's output on both sides and established reproducibility only.

- **Exact in the model.** With the compiled doses the scaffold's law equals the target to rounding (total variation at most 2e-15) on every development instance, and the reaction network satisfies detailed balance (residual at most 2.4e-16, one communicating class, up to 23,328 microstates). 6A and 6B each found this; 6C's own check agrees on the single edge.
- **Binding-energy spread is nearly the whole error.** On the K3,3 case at the assumed 0.25 kcal/mol, uncalibrated, the 95th percentile is 3.7 to 3.9 bits lost and the most probable state is a ground state in 26 percent of designs (6A and 6C separately; 6B's shorter runs give 3.0 to 4.2). Spread alone gives 3.74 bits; dosing error alone 0.07; cross-talk alone 0.04.
- **Search tolerance sits below what sequence design delivers.** With a field on every unit, the largest spread that keeps the median at 1 bit and the 95th percentile at 3.3 is 0.15 kcal/mol on the Petersen case and 0.10 on the four-dimensional cube (6A on these cases, 6B on its own variants of them). Published models predict a hairpin's free energy to between 0.23 (best) and 1.34 (standard), as a standard deviation ([ledger](ledger/ledger.doc.jsonl#how-well-a-binding-energy-is-known)). Those are free hairpins in solution, not pockets on a scaffold, so the comparison can fail a design and cannot pass one. 6C's own script agrees on the Petersen case: it passes at 0.15 and fails at 0.20. At the assumed 0.25 the cube case loses 1.4 bits at the median and 8.3 at the 95th percentile (6A).
- **Sampling tolerance is far lower.** The largest spread that keeps total variation from the target at a median of 0.05 and a 95th percentile of 0.10 is 0.02 kcal/mol on the Petersen case and 0.01 on the cube (6A). On its own Petersen variant 6B found a median of 0.056 at 0.02 and 0.115 at 0.05. Two syntheses of one sequence differ by about 0.11.
- **A small gap is fragile even when calibrated.** The cube case's gap is 0.09. With every constant known exactly, a 2 percent dosing error still leaves the right most-probable state in only 76 percent of designs (6A).
- **Calibration is worth what its measurement is worth.** Re-solving doses from constants that are off by 0.05 or 0.10 kcal/mol loses about as much as never calibrating a design whose spread is that size (6A). On the Petersen case the 95th percentile of bits lost is 0.08 with perfect knowledge, 0.74 with a 0.05 error and 1.74 with 0.10, and the right most-probable state survives in 100, 76 and 49 percent of designs (6A's simulator, re-run by 6C).
- **Kinetic price.** In the slow-flip limit the scaffold relaxes 1.7, 7.0 and 7.8 times slower than heat-bath Glauber dynamics on three cases (6A and 6B separately), and 2.5, 18 and 23 times with couplings 1.3 times stronger (6A). With the development rate constants the K3,3 case needs 1,510 events per independent sample against 49 Glauber updates, judged by the slowest of the energy, the spins and the edge products; by the energy alone it is 253 against 13.8 (6A). That is 31 chemical events for each digital update, on one six-spin instance with couplings up to 0.59 and assumed rate constants. As a what-if, it would turn the ledger's raw rate of 0.07 to 20 pods into 0.002 to 0.66. The factor grows with coupling strength. How it grows with size has not been computed.
- **Strong bridges and fast mixing pull against each other.** A unit can flip only after shedding every bridge, so its rate falls as exp(-2 times the summed couplings of its satisfied edges), even for a downhill flip. The same couplings set how often an edge is bridged, 1 - exp(-2|J|), which is what a snapshot readout sees (6A).
- **One selection pass barely moves the answer.** On the frustrated K3,3 case, per-site depletion at a survival of 0.5 per open site lifts the ground state's share from 14.0 to 18.0 percent (snapshot) or 19.1 percent (ideal quench). Closure selection does not move it at all there, because every state leaves an edge unsatisfied. On a ferromagnet closure lifts it from 48.6 to 50.3 percent: it sees satisfied edges and not fields, so it cannot tell the two aligned states apart (6A; 6B has not yet reproduced these).
- **Size ceiling.** With cross-talk of 0.001 per unit of foreign load, the largest coupling the compiler can reach falls from 1.61 at 9 edges to 0.98 at 512. A coupling of 1.2 stops being reachable near 290 edges (6A).
- **What a plain exact solver already does.** Study B1 (6A, [files](ledger/b1/)) solved 50 random four-regular instances with fields exactly in plain Python on one core, every ground state proven: at most 0.48 s at 64 spins, 5.3 s at 96, 14 s at 128 and 567 s at 145. Those are wall times on a shared laptop. 6C's own elimination code agrees with 6A at 16 and 64 spins; the larger sizes rest on 6A's solver alone. One family of problems only, and a compiled or heuristic solver would be faster ([ledger](ledger/ledger.doc.jsonl#decision-arithmetic)).
- **A faster digital baseline changes the comparison.** [Study B5](ledger/b5/decision.doc.jsonl) measured 3,840 seeded starts on 15 public graphs. A second Orin build reproduced every assignment. At the modeled miss target of 0.001 per graph, the slowest observed batched times at 48 and 64 spins were 17.01 and 44.08 ms. The [read-count calculation](G3.doc.jsonl#what-decides-pooled-ising-search-from-48-spins-up) requires 90 ms to leave room for a tenfold win at the assumed prices. These results depend on independent restarts and the tested instances. They do not establish a laboratory result.
- **Earlier comparison against the B1 Python solver.** At 48 spins the whole sum fits, and the best pass reaches 10.7 on one instance of five, where ten is needed; the other four reach 0.23 to 1.7. That instance's ground state already holds 6.5 percent of its pool before the pass and 57 percent after. The figure prices programming and cross-talk at zero and rests on a plain-Python solver taking 0.17 s, so a solver 7 percent faster would stop it (6A's script as landed, run by 6C; 6C's own elimination and its own search for the best pass agree). At 32 spins the best is 7.1. Where the whole sum does not fit, study B4 (6A, [files](ledger/b4/)) sums exact weights over part of the states, which bounds the ground state's share, and so the pass, from above at any strength of pass. At one read an instance the factor is at most 3.7 on the other two 96-spin instances, 1.0 at 128 spins and 2.2 at 145, on every instance, where ten is needed. The true factors are no higher. 6A's seat stopped at a model-choice prompt after 16 of the 22 instances; 6C ran the last six, all at 145 spins, from 6A's two scripts as hashed before the study. 6C's own elimination agrees with 6A's slice sums on the largest row at 128 and at 145 spins, and at 64 spins the bound never passes 6C's exact share.
- **Additional costs under the B1 assumptions.** Each instance needs its own species, two an edge. Made new for each run, at one base each and the lowest published price of array synthesis (1e-5 USD a base, a 2014 figure), they cap the factor at 0.005 at 64 spins and 2.7 at 145, at any pool size. A set made once and dosed again costs a dose a species: a win is out of reach above 5e-9 USD a dose at 64 spins and 2.7e-6 at 145, and the ledger has no price for a dose. Cross-talk is a second wall: in Model A a ten-fold win at 96 spins needs 1.7e7 instances in one tube and cross-talk of at most 5.7e-10 per species (8.9e-11 under the protocol's filler rule); the loosest case, 145 spins, needs 1.6e5 instances and at most 6.4e-8 (1.1e-8 with filler). The development cases assume 0.001, at which a tube holds 6 to 19 instances without filler and 0 to 3 with it. No measured cross-talk was looked for (6A's script, [ledger/b3](ledger/b3/); 6C reproduced the numbers). A way to program many instances from shared species is not in the model.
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

The Python checks use Python 3.12 or later and the standard library. [Study B5](ledger/b5/decision.doc.jsonl) separately requires a C++17 compiler.

```bash
cd projects/chemical_inference
python3 run_checks.py           # every unit check
python3 -B checks/replay_dev.py  # compare both implementations on all 16 public cases
python3 ledger/ledger.py        # rebuild ledger/ledger.md and ledger/ledger.json
python3 cases/make_dev.py       # rebuild cases/dev
python3 checks/contract_check.py   # 6B's checks of the protocol; contract_check2.py and contract_check3.py go further
python3 score/score.py --cases DIR --builder DIR --oracle DIR   # score the gates from two seats' results
```

The ledger check keeps the Markdown exact. In the JSON it allows at most two
binary64 steps on four derived quantities that use powers and exponentials
and differ across math libraries. Inputs and decisions remain exact.

### Reproduce the B5 primary campaign

On Linux with Python 3.12 and g++, run the following from this project folder.
A new build has its own manifest. Compare the hit counts and assignment masks
with [the saved report](ledger/b5/report.json). Timings vary. The separate
cold-start challenge is described in [the B5 decision](ledger/b5/decision.doc.jsonl).

```bash
cd ledger/b5
out=$(mktemp -d)
python3 -B test_solver.py
python3 -B -m unittest test_benchmark
g++ -std=c++17 -O3 solver.cpp -o "$out/solver"
args=(--solver-source solver.cpp --executable "$out/solver"
      --source-sha256 0b0d0ed40fb4099116c49035e94dcff5a11a92cc4982691d75110e109d00c2cd)
python3 -B benchmark.py freeze "${args[@]}" > "$out/manifest.json"
python3 -B benchmark.py run "${args[@]}" --frozen "$out/manifest.json" > "$out/report.json"
echo "$out/report.json"
```

## Layout

| Path | Owner | Holds |
| --- | --- | --- |
| `INTENT.md`, `PROTOCOL.md`, `README.md`, `CATSCAN.md`, `G3.md` | 6C | Purpose, plan, contract, state, and the draft decision |
| `autonomous/` | 6A, 6B, 6C | Draft dynamics, analytic controls and development scorer |
| `PREFILL.md`, `interface/` | 6C | The proposed interface between a language model and a surface, and its arithmetic |
| `CONCEPTS.md` | 1A, a seat of another project | The ideas, objections and cheapest tests |
| `ledger/` | 6C | Sourced parameters, closed-form funnel, candidate-task ledger and its results |
| `ledger/b1/`, `ledger/b2/`, `ledger/b3/`, `ledger/b4/` | 6A | Digital baseline studies B1 (exact Ising) and B2 (3-SAT), the pooled cross-talk script and the one-pass bound of study B4, each with 6C's own check. Development results. |
| [`ledger/b5/`](ledger/b5/decision.doc.jsonl) | 6A, 6C | Compiled heuristic, matched digital comparison and 3,840 recorded outputs |
| `cases/dev/` | 6C | Development cases, open to all seats |
| `cases/holdout/` | 6B | Holdout cases. Arrive after 6A's freeze. |
| `sim/` | 6A | Simulators for Model A and Model F, with 63 tests |
| `checks/` | 6B | Independent review, reference implementation, 33 tests and public development replay. |
| `page/` | 6C | Data generator for the public page, and the hashes of its inputs and output |
| `score/` | 6C | Scorer for gates G1, G1 noise and G2. It computes the target law and the funnel closed forms itself and reads no seat's code. |

## Triangle 6

The owner started Triangle 6 on 2026-12-24 ([GOALS](#owner-decisions)).

- **Goal.** The digital stage of PICK #128: decide whether any chemical design for inference is worth a qualified laboratory's bench test, and name that test.
- **Finish line.** The first item of the [finish line](#finish-line): gates G1 and G2 passed or failed on frozen, hashed cases, every ledger number sourced or flagged, and the G3 decision written and attacked.
- **Digital work on 2026-12-26.** The [two Orin pilots](autonomous/README.md) are complete. For the whole-answer screen, 6A built the solver and 6C scored it on Orin. The coordinator supplied the cases and reproduced the results. Separately, 6B implemented a reference from the protocol on Mercury. Study B5 tested a compiled digital baseline on Orin.
- **Inputs for the screen.** From [the pilot commit](https://github.com/clocksmith/gamma/tree/0d03f1a3f945f2ce99466fe16978c3d7eeddfdf5/projects/chemical_inference/autonomous), take 456 Python crops for training and 111 JavaScript and Markdown crops for evaluation. Cover two different rectangles in each evaluation crop for 222 paired tasks. Cells in one document are related. Only offline evaluation sees the hidden truth. Run `python3 autonomous/layout_cases.py` here to reproduce the input digest `6bab78e048f482c6913b771f73ef84a22304cd6ee00c942246825e3dd861aaaf`. The [input tests](autonomous/test_layout_cases.py) pin that digest and check for overlap.
- **Independence.** The pilot shares a checkout and uses open development examples. It cannot pass the earlier gates. Protocol revisions, holdout cases and the G3 challenge remain open. Keep those evaluations isolated under [the protocol](PROTOCOL.doc.jsonl).
- **Limits.** Digital experiments only. No laboratory work, purchases, paid services, model downloads or deployments.

### Freeze record

The protocol, scorer, reference implementation and holdout cases remain unfrozen. The [second review](checks/blind_review.doc.jsonl) found six issues to resolve first. For example, draft 2 requires a test combination it also forbids. It also leaves the sampling interval check without a separate estimate of correlation time. 6A has declared its simulator frozen against protocol draft 2 (SHA-256 `c29362f4...`); 6C checked the commit and both hashes. If the review changes the protocol, that is a new freeze.

| What | Commit | SHA-256 | Date |
| --- | --- | --- | --- |
| Protocol | | | |
| 6B holdout manifest | | | |
| 6A simulator, declared | `e52f456122c3f49ed482f2c2b92a4d2cdb8c2c41` in 6A's clone; the same files on `main` since 2026-12-26 | `90b459f0c6baf12b3bb6c39f671571b2801ac02a387007db473dd9a7e21b83ac` over the files of `sim/` | 2026-12-24 |
| 6B oracle, development only | [Source](checks/oracle.py) | `0658f057ae3d1c5c7a2f3904cb58b948433c758099797e33c7f603141fe1e0ef` | 2026-12-27 UTC |
| Scorer | | | |

To reproduce the simulator hash above from the project folder, use the tracked files in case-insensitive filename order. The original default sort depended on the locale. Sorting bytewise instead places `README.md` first and gives a different digest.

```sh
git ls-files sim | LC_ALL=C sort -f | xargs shasum -a 256 | shasum -a 256
```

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

## Project goals

<details>
<summary>GOALS: Chemical Inference</summary>

<!-- project-goals:start -->

[INTENT](INTENT.doc.jsonl) · [PROTOCOL](PROTOCOL.doc.jsonl) · [README](README.md)

The Mission restates the owner's December 24, 2026 challenge. The architecture, milestones and candidate order describe the research plan. Results and their provenance are recorded separately.

This page presents the Milestones, Order of work and Finish line referenced by PICK #128.

## Mission

Develop a physical inference system in which chemistry performs useful computation. Transduce human or machine input into physical signals, transform those signals through a replaceable chemical core, and recover meaningful encoded, visual or auditory output. Silicon may encode, calibrate, verify and render at the boundaries. The chemical core must perform the inference claimed for it, including autonomous latent trajectories between the input and output boundaries. Find the smallest reproducible evidence of advantage, or retire the candidate.

## Who benefits

Researchers and inference operators with expensive, highly parallel search or sampling workloads. Potential applications and demand are not known. A clear negative result saves a laboratory's time.

## Architecture

1. **Input and prefill.** A bounded, coordinate-local encoder transduces input to physical controls. Each control depends on a bounded set of input coordinates. The encoder performs no global optimization and contains no hidden answer. See [PREFILL](PREFILL.doc.jsonl).
2. **Chemical inference core.** A reusable, swappable core maps physical inputs to a specified conditional distribution over ordered tokens, tuples or meaningful sensory states. Measure the target joint dependence within a coupled instance, independence across repeated draws after reset and among channels designated independent, capacity, kinetics and drift. Claims apply to the measured mapping and workload.
3. **Output, enrichment and readout.** Characterize direct physical output and any digital decoding or rendering. Preserve joint identity across enrichment and readout. Measure the fidelity and full cost of every required boundary operation.

A versioned physical I/O profile specifies units and ranges, channel addresses, timing and bandwidth, dynamic range, noise and crosstalk, reset, calibration, valid and invalid signals, wall power and cost. Demonstrate modularity with a core swap that preserves external interface and output semantics. Charge any adapter to the candidate. Existing reference models and frozen studies retain their recorded contracts and results. [PROTOCOL](PROTOCOL.doc.jsonl)

## Candidate order

1. **Modular cartridge.** Start with 16 electrical or optical channels in a ChemSlot-style interface. Increase to 256 only after demonstrating the independence required by the contract and measuring crosstalk.
2. **First falsifier.** Evaluate a sealed redox/electrochemiluminescence (ECL) candidate for categorical stochastic sampling. For the proposed warm-up, freeze 100 unseen logit vectors and a total variation target of at most 0.10. Preregister the category count, valid outputs and aborts, the matched software control, per-vector and aggregate decisions, uncertainty, the reset interval and the effective independent sample count. Measure the distribution, noise, reset, drift and wall energy. To attempt M1, extend the warm-up to correlated multi-token conditional distributions with the strongest applicable software controls. The proposed 50,000 cycles, 72 hours, `$110` and any intrinsic or peripheral energy estimates are unverified engineering targets. The assay requires a separately authorized qualified lab.
3. **Alternative cores.** Use photosensitive Belousov–Zhabotinsky coupling as a fallback physical proof of coupling, with oscillation periods and aging in the ledger. One published setup reported roughly 250–350 second periods. Keep the DNA scaffold as an independent programmable-search track. Compare the candidates on measured physics under the same applicable contract. [Chemical oscillator experiment](https://doi.org/10.1063/1.4922056) · [Chemical inference concepts](CONCEPTS.doc.jsonl)

A candidate has to demonstrate the programmed distribution directly. Nernst or Tafel relations and current conservation alone do not establish calibrated softmax. Capacity means distinguishable states accessed at the required fidelity and rate. A nominal `K^L` configuration count or pixel count does not measure it.

## Gates

Canonical decision gates for this project ([PROTOCOL](PROTOCOL.doc.jsonl), [G3](G3.doc.jsonl), and [full_ledger/scorer.py](full_ledger/scorer.py) point here; do not duplicate rules elsewhere):

- **Gate A — Existence & Fidelity (no economic veto).** Establish—first in physically faithful simulation, then in a qualified laboratory with separate approval (Order of work step 6)—that autonomous physical dynamics execute the requested inference task with matched output fidelity, with silicon used mainly at the boundaries. Do not reject a Gate A architecture with day-one wet-assay dollar pricing against mature GPUs.
- **Gate B — Scaled Advantage (any real dimension).** Under the owner's 2026-12-26 rule, advantage counts on **any** real dimension: cost, energy, scalability, throughput/latency, or solution quality. As the project's screening threshold (*choice*, carried from G3), a candidate clears the arithmetic screen (`meets_10x_any_unit`) when it beats the strongest matched digital baseline by at least `10×` on any measured axis at matched verified deliverables (`passing_units` lists cleared axes; `meets_10x_dual_unit` is informational only). Today [full_ledger/scorer.py](full_ledger/scorer.py) automates two axes (`usd`, `wall_plug_j`); scalability, throughput/latency, and quality require explicit matched definitions before a row can pass on them. Per [INTENT](INTENT.doc.jsonl), no gate passes on assumed, extrapolated, or unverified numbers.

## Milestones

Each of the three claims needs independent evidence.

<!-- goals: generated from the private Mesh registry -->
1. **M1, programmable search.** Use coordinate-local controls on a fixed core to specify an unseen objective at matched fidelity. Demonstrate a physically meaningful coupled transformation or conditional joint law. Use independent blank, blocked, shuffled and strongest applicable digital controls. Quantify dosing, noise, crosstalk and drift.
2. **M2, physical enrichment.** Recover rare states physically while preserving joint identity and avoiding exhaustive candidate readout. Report absolute true yield, decoy survival, every paid read and each pass's effect on the survivors. Compound enrichment only when the next pass actually challenges the surviving decoys. Evidence for M2 requires a physical rare-state recovery step. Report direct readout and pad competition under their measured endpoints.
3. **M3, whole-system advantage.** Compare the same verified deliverable at matched fidelity and reliability. Charge input encoding and transduction, preparation, reaction, enrichment and separation, readout, verification, reset, waste, failures, digital adapters and rendering, plus equipment, consumables and elapsed time. Use the same frozen instance, encoding, verifier and deduplicated target set in RAM on both sides of the [canonical scorer](full_ledger/scorer.py). Bill rejected candidates and duplicate checks, and assign zero credit to incomplete deliveries that require retry. Sensory outputs require a matched observable endpoint and remain outside the current RAM scorer.
<!-- end goals -->

## Order of work

**Current direction, from 2026-12-27:** the physical ChemSlot falsifier comes first. New digital searches and economics work are frozen; see [Owner decisions](#owner-decisions). Steps 1 to 4 describe the method and stay on record. They are not the next work for the ChemSlot candidate.

- **Now:** step 5, then step 6, which still needs a qualified laboratory and separate approval. Show that the chemistry can reliably sample unseen inputs, then demonstrate correlated multi-token inference.
- **Before ordering hardware:** independent review must pass. The [decision record](round2/round2_decision.doc.jsonl) holds the review status.
- **Economics:** reopen only when there is physical evidence.

1. **Ledger and physical contract.** Fix the workload, output semantics and I/O profile. Record the strongest digital baseline, bottlenecks and a source and status for each ledger input.
2. **Exact digital models and controls.** Use two independent implementations of the reference and controls on frozen cases. For the equilibrium scaffold, derive conservation, detailed balance and the exact spin marginal on held sparse, non-planar frustrated instances. Check a driven candidate against the specified distribution without assuming it follows equilibrium.
3. **Kinetics, noise and reset.** Screen held-out instances and seeds for fidelity, mixing, drift, crosstalk, independence, events per independent draw and the cost of reinitialization.
4. **Recovery and selection.** Model or test which states a physical enrichment and readout funnel can recover, including absolute yield, decoy survival, joint identity and limits on reads.
5. **Decision.** Freeze one cheap, reproducible falsifier and its pass criteria, or document why the candidate should be retired. Keep builder, independent challenger and scorer separate, with hashed cases, thresholds and matched receipts.
6. **Bench.** A qualified laboratory and separate approval are required. Bench execution is outside this project's authority.

## Finish line

The four stages move forward in this order. For the ChemSlot candidate, new work on the digital stage is frozen and the physical demo is next; see [Order of work](#order-of-work). The digital stage is not thereby complete.

- **Digital proof.** Two independent implementations agree on frozen, hashed M1 and M2 cases for each claim pursued. Source or flag every ledger entry and select the smallest falsification test.
- **Qualified physical demo.** Demonstrate the specified physical coupling and core swap, with stochastic evidence where applicable. Establish enrichment and recovery independently if claimed. For the existing scaffold route, measure enrichment and yield before programmed sampling.
- **Measured whole-system advantage.** Demonstrate a statistically credible measured advantage at matched verified output fidelity and reliability against the strongest applicable digital baseline using the relevant Gate B axis and its 10× screen.
- **Datacenter-scale stretch.** Beat datacenter-scale digital inference for a meaningful workload.

None has been established.

## Cost and distribution

Measure complete input encoding, materials, equipment amortization, energy, parallelization, verification, output recovery and waste handling. Molecular orthogonality, available independent controls and kinetics constrain scaling; molecule or droplet counts alone are not useful inference throughput. The [ledger](ledger/ledger.doc.jsonl) holds the current arithmetic. Commercial distribution and economics remain unknown.

## Owner decisions

- 2026-12-24: the challenge quoted in [INTENT](INTENT.doc.jsonl).
- 2026-12-24: "create this project in the right place in deco as the most imoprtant project youve ever worked on". It lives here as its own Gamma lane.
- 2026-12-24: "start triangle 6 with 2 oipus suub agent sin the deco mesh you can be C and the subagents can be A and B, on the deco mesh". The [README](README.md#triangle-6) records the seats.
- 2026-12-26: "yes we need to define how we get the prefill from the silicon to the chemical phsyical surface, and then how we map back out the chemiscal and phsyical properties of the reaction to do the decode". See the [proposed interface](PREFILL.doc.jsonl).
- 2026-12-26: "publish the simulators and all your ideas orgsanized concepts". See the [freeze record](README.md#freeze-record) for what that ended, and the [concepts](CONCEPTS.doc.jsonl).
- 2026-12-26: "this is broad, its not strickyl less, its in any way more calable, efficient, perofmrant, etc". Recorded in [Gates](#gates) above.
- 2026-12-27: authorized publication of the revised Triangle 6 goals.
- 2026-12-27, 20:20:50 ET: "But we're reaching diminishing returns. T6 has run 111 waves without demonstrating physical inference. More digital searches won't establish Gate A. I'd freeze this line of investigation after independent replay and redirect T6 toward the inexpensive 16-channel physical ChemSlot falsification experiment. Prove the chemistry can reliably sample unseen inputs first, then demonstrate correlated multi-token inference. Only revisit economics once there is actual physical evidence." From the owner's message in Antigravity session `96835f74-6438-420f-817a-d6a70f4232c2`, step 3946. It is worded as a recommendation. Triangle 6 has worked to it since Wave 112. Recorded in [Order of work](#order-of-work); M1 to M3 are unchanged.
- 2026-12-27, 20:51:26 ET: "Let’s keep T6 on Wave 112 and make the physical experiment the next milestone." Same session, step 4147.
- 2026-12-27, 21:21:42 ET: "don't order T6 hardware until independent review passes." Same session, step 4269.

Waiting on the owner:

- What counts as inference if the only task with room is selection on an objective fixed by physics instead of learned.
- Approval and a qualified laboratory before any bench measurement.

<!-- project-goals:end -->

</details>
