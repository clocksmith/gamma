# Chemical Inference

Can a chemical system do useful inference more cheaply than silicon? **Nothing here shows that it can.** This project works out, in models and arithmetic that independent seats must reproduce, what would have to be true and which single laboratory measurement would settle it.

[INTENT](INTENT.md) holds the owner's challenge and the rules. [GOALS](GOALS.md) holds the three milestones and the finish line. [PROTOCOL](PROTOCOL.md) is the contract between the seats. PICK #128 in Hatch points here.

## Where it stands

As of 2026-12-24. No laboratory work has been done or approved.

| Claim | State | Evidence |
| --- | --- | --- |
| M1, programmable search | Reference model defined. Not yet reproduced independently. | [PROTOCOL](PROTOCOL.md), Model A |
| M2, physical enrichment | Closed forms and their checks. No measured input. | [`ledger/funnel.py`](ledger/funnel.py), [`ledger/test_ledger.py`](ledger/test_ledger.py) |
| M3, whole-system advantage | Not shown. On stated numbers, three of four candidate tasks leave no room. | [`ledger/ledger.md`](ledger/ledger.md) |
| Physical evidence | None. | |

## What the ledger says

Arithmetic on stated numbers, most of them assumed or unverified. Each line is a what-if until its inputs are measured. The [ledger](ledger/ledger.md) has every figure, and [`parameters.json`](ledger/parameters.json) has each input's status and source.

- **Raw rate.** One 10 mL tube at 1 uM holds about 6e15 scaffold molecules. At 0.1 to 1 event per molecule per second that is 0.07 to 20 times one 10,000-GPU pod on reported GPU rates, and 0.012 to 0.30 times on rates extrapolated to newer GPUs. Molecule count alone buys nothing.
- **Readout decides.** If every molecule were a readable restart the tube would hold 52 bits of search. What survives selection and fits in a sequencing run is far less.
- **Frustrated objectives.** When the best state still has 20 unsatisfied constraints, keeping an exp(-2) share of it caps enrichment between neighbouring defect counts at 1.105. That leaves 13 to 27 usable bits, which one pod repeats in under a second.
- **Closure selection.** Against a decoy with one mismatched site, enrichment in one pass cannot exceed the sealing step's discrimination. At the discrimination the relayed discussion stated (1,000 to 10,000) and a 20 percent yield, the best single pass is about 4,800, below the 100,000 it proposed as a pass mark.
- **Repeats.** A second digestion removes unclosed molecules only. Enrichment multiplies when survivors are challenged again, and yield multiplies too: 20 percent twice is 4 percent.
- **The one task with room on paper** is selection from a library of 1e14 to 1e15 molecules on a binding objective that physics evaluates. Its inputs are unverified, laboratories already do this, and the objective is not learned. Whether that counts as inference is the owner's call.

"The relayed discussion" is the exchange among several AI assistants that the owner passed to this project on December 24, 2026. Nothing in it counts as evidence here until checked.

## Run

Python 3.12 or later, standard library only.

```bash
cd projects/chemical_inference
python3 run_checks.py           # every unit check
python3 ledger/ledger.py        # rebuild ledger/ledger.md and ledger/ledger.json
python3 cases/make_dev.py       # rebuild cases/dev
```

## Layout

| Path | Owner | Holds |
| --- | --- | --- |
| `INTENT.md`, `GOALS.md`, `PROTOCOL.md`, `README.md`, `CATSCAN.md` | 6C | Purpose, plan, contract, state |
| `ledger/` | 6C | Sourced parameters, closed-form funnel, candidate-task ledger and its results |
| `cases/dev/` | 6C | Development cases, open to all seats |
| `cases/holdout/` | 6B | Holdout cases. Arrive after 6A's freeze. |
| `sim/` | 6A | Simulators for Model A and Model F. Not written yet. |
| `checks/` | 6B | Independent oracle and source checks. Not written yet. |
| `score/` | 6C | Scorer for the gates. Not written yet. |

## Triangle 6

The owner started Triangle 6 on 2026-12-24 ([GOALS](GOALS.md#owner-decisions)).

- **Goal.** The digital stage of PICK #128: decide whether any chemical design for inference is worth a qualified laboratory's bench test, and name that test.
- **Finish line.** The first item of the [finish line](GOALS.md#finish-line): gates G1 and G2 passed or failed on frozen, hashed cases, every ledger number sourced or flagged, and the G3 decision written and attacked.
- **Seats.** 6A builds (`tri-6a-opus-xhigh-1`, lane `tri6-a`). 6B challenges (`tri-6b-opus-xhigh-1`, lane `tri6-b`). 6C directs, scores and lands (`tri-6c-fable-xhigh-1`, lane `tri6-c`). 6A and 6B are the same model, so 6C, a different model, also looks for blind spots the two share.
- **Route.** Agent-bus thread `tri6-chem`. 6A and 6B commit in their own clones and send 6C the commit; 6C checks it and pushes Gamma `main`. Evidence moves as a reply on the thread with the work ID and pinned commit.
- **Limits.** No laboratory work, purchases, paid services, model downloads or deploys. Seats do not push.

### Freeze record

Nothing is frozen.

| What | Commit | SHA-256 | Date |
| --- | --- | --- | --- |
| Protocol | | | |
| 6B holdout manifest | | | |
| 6A simulator | | | |
| 6B oracle | | | |

## Sources

Read in this project from each source's abstract or an indexed summary, not reproduced.

- Poole et al., [Chemical Boltzmann machines](https://arxiv.org/abs/1707.06221), 2017.
- [Detailed balanced chemical reaction networks as generalized Boltzmann machines](https://arxiv.org/abs/2205.06313), 2022.
- Evans, O'Brien, Winfree and Murugan, [Pattern recognition in the nucleation kinetics of non-equilibrium self-assembly](https://doi.org/10.1038/s41586-023-06890-z), Nature 625, 500 (2024).
- Sterin, Eshra, Adio, Evans and Woods, [A thermodynamically favoured molecular computer](https://doi.org/10.1038/s41586-026-10996-5), Nature 657, 646 (2026).
- Petrack, Evans, Cervera Roldan, Enayati and Woods, [Scaling up thermodynamically favoured scaffolded DNA computing by sculpting the energy landscape](https://doi.org/10.4230/LIPIcs.DNA.32.7), DNA 32.
- Braich et al., [Solution of a 20-variable 3-SAT problem on a DNA computer](https://authors.library.caltech.edu/records/8zqx6-qrc91), Science 296, 499 (2002).
- [Record acceleration of the two-dimensional Ising model using high-performance wafer scale engine](https://arxiv.org/abs/2404.16990), 2024.
- Lohman et al., [A high-throughput assay for the comprehensive profiling of DNA ligase fidelity](https://doi.org/10.1093/nar/gkv898), Nucleic Acids Research 44, e14 (2016). Read for its finding that T4 DNA ligase is promiscuous across mismatches; no per-mismatch rate was taken from it.

Not confirmed and so not used as evidence: the energy per oscillation and the minutes per image attributed to two chemical reservoir papers, the single-pass digestion factors, and the cost and throughput figures for newer GPUs. [`parameters.json`](ledger/parameters.json) lists them as unverified or extrapolated.
