# INTENT: Chemical Inference

[GOALS](README.md#project-goals) · [PROTOCOL](PROTOCOL.md) · [README](README.md)

Need and Target are the owner's December 24, 2026 challenge, in their words. The rest is an assistant's draft by Triangle 6. Where the owner decided something, the text quotes them with the date.

PICK #128 copies Invariants and Non-goals from this file. Change them here.

## Need

Digital inference spends energy and memory advancing latent states one step at a time. The owner asked whether matter could do that work instead (their prompt, relayed to this project with the replies it drew):

> Can we formulate an inference model whose computation happens almost entirely through chemical reactions? Silicon can store weights, encode inputs and interpret outputs, but ideally the chemistry does most of the computation using inexpensive, readily available materials: organic compounds, atmospheric gases, common salts, etc.
>
> Ignore real-time token generation. Imagine a chemical system exploring billions of latent trajectories concurrently for hours or days, without repeatedly reading intermediate states back into silicon or collapsing them into tokens.

## Target

> The moonshot is to exceed an entire GPU datacenter in useful inference throughput per dollar over the same period.
>
> But can we demonstrate any measurable advantage over silicon first? What mathematical properties would the reaction network require, and what's the smallest reproducible experiment that could establish a win in throughput, energy, cost or solution quality against a matched computational baseline?

This project answers the last two questions on paper and in simulation: which properties the reaction network needs, and which single experiment would settle whether an advantage exists. It ends at a decision a qualified laboratory could act on. It does not run that experiment.

## Alternatives

Chemistry that computes:

- [Chemical Boltzmann machines](https://arxiv.org/abs/1707.06221) and [detailed-balanced reaction networks](https://arxiv.org/abs/2205.06313) give the theory for sampling a programmed distribution. A December 2026 search found no laboratory sampler of a programmed, frustrated objective.
- [Multifarious DNA self-assembly](https://doi.org/10.1038/s41586-023-06890-z) programmed 917 fixed tile species by concentrations alone and classified 18 images over a 150-hour anneal. A fixed network with concentration inputs has a physical precedent; it is far slower than the arithmetic it replaces.
- [A thermodynamically favoured molecular computer](https://doi.org/10.1038/s41586-026-10996-5) runs reusable programs on one scaffold. [A study from the same group](https://doi.org/10.4230/LIPIcs.DNA.32.7) reports that repeating a binding domain magnifies the spread in binding energy.
- [A 20-variable 3-SAT DNA computation](https://authors.library.caltech.edu/records/8zqx6-qrc91) searched all 2^20 assignments. Parallel molecules bought it 20 bits, once.
- [Formose reservoir computing](https://doi.org/10.1038/s41586-024-07567-x) shows physical nonlinear processing, not a programmable optimizer.
- In vitro selection and DNA-encoded libraries already search libraries of about 10^14 molecules by binding, amplification and sequencing. The objective there is fixed by physics, not programmed.

What chemistry has to beat:

- GPU and wafer-scale Ising samplers ([one wafer-scale system reports 61,854 spin flips per nanosecond](https://arxiv.org/abs/2404.16990)), parallel tempering and exact solvers.
- Conflict-driven SAT solvers for constraint problems, and learned affinity models for binding objectives.
- Thermodynamic sampling chips, which do the same physical sampling in silicon.

What would be hard to copy: nothing yet.

## Invariants

- Three claims stay separate: programmable search, physical enrichment and whole-system advantage. Evidence for one is never reported as evidence for another. A known answer spiked into a sample tests enrichment only.
- The compiler is coordinate-local: each reagent control depends on a bounded number of input coordinates. It performs no global optimization and hides no answer in the controls.
- Use a fixed topology, exact stochastic dynamics where copy counts are small, independently held-out instances, and realistic noise and readout limits.
- Every number behind a claim carries a status (measured, reported, secondary, extrapolated, assumed or unverified) and a source. No gate passes on an assumed, extrapolated or unverified number.
- Builder, holdout author and scorer are separate seats. Cases, scorer and thresholds are frozen and hashed before any comparison. A run whose isolation was not enforced is labelled a development run.
- The digital baseline is the strongest applicable method for the task, named before the comparison, not the same algorithm run on slower hardware.
- Account for all fuels, reagents, synthesis, compartments, mixing, sensing, sorting, disposal, equipment and elapsed time, on both sides.
- Commodity chemistry is a constraint to test, not an established implementation.
- A simulated result is never reported as a physical one.
- Physical experiments require a qualified laboratory and separate approval.

## Non-goals

- No requirement for real-time token generation or physical encoding of a transformer's full weights or vocabulary.
- No wet-lab recipe, purchase, scale-up or claim that an arbitrary learned energy landscape or datacenter advantage has already been demonstrated.
- Not part of Inkling or Self-Transform. No shared runs, scores or claims.
- No quiet change to what "inference" means. If the only task that survives has an objective fixed by physics instead of learned, that goes to the owner as a decision.
