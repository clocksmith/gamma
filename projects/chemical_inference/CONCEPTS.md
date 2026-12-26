# Concepts: tokens and molecules

**A mixture at equilibrium and a language model turn scores into odds with the same formula. That identity is exact. No useful speed, cost or accuracy has been shown.**

This page collects the ideas behind using chemistry to draft tokens, and what is wrong with each. [PREFILL](PREFILL.md) is the worked-out interface for one of the two routes below. Every idea carries a label:

- **Known:** textbook, or in the cited source.
- **Arithmetic:** follows from stated numbers. Many of those are assumed.
- **Proposed:** our idea. Nobody here has tested it.

The owner's direction on 2026-12-26: "next tokens are picked in batches, imagine this on a mega scale with chemistry equilibriums and ways to map them back to tokens".

## 1. Same formula

A language model gives every possible next token a score. Token `i` with score `z_i` is picked with probability

```text
p_i = exp(z_i / T) / sum over j of exp(z_j / T)
```

At equilibrium, the share of molecules in state `i` with free energy `G_i` is

```text
p_i = exp(-G_i / RT) / sum over j of exp(-G_j / RT)
```

So a score is a negative energy, and the model's temperature setting is a temperature. Drawing one molecule draws one token. **Known.**

## 2. Where the work is

A model's scoring pass is fixed arithmetic. The same prompt gives the same scores, up to rounding. Chance enters only at the last step, when one token is drawn from those scores, and that draw costs almost nothing. **Known.**

So replacing the dice with molecules saves nothing. Chemistry has to take over scoring work, or solve a drafting problem that a GPU finds hard. This is the main test for every idea on this page.

## 3. Silicon to chemistry

The GPU reads the prompt once. Two ways to hand over what it knows:

| | Surface ([PREFILL](PREFILL.md)) | Strands (this page) |
| --- | --- | --- |
| What crosses | 64 numbers from the model's last hidden row, 4 bits each | A short list of candidate tokens for each of the next few positions, each with a score |
| Written as | Light on 128 spots of a coupled film | The concentration of one DNA strand per candidate and position |
| Learned weights sit in | A linear readout on silicon | Binding energies between strands, the same for every prompt |
| Reading gives | One image, turned into four token numbers | One sequence per molecule, each a full draft |
| Chance | Unwanted noise | The draw itself |
| Main doubt | Does the film add anything to the 64 numbers? | Can it beat a tiny piece of code? |

For the strands, a candidate's concentration carries its score. In a dilute mix with strands in excess, a strand's chemical potential is `mu = mu0 + RT ln c`, so a score difference of `d` is a concentration ratio of `exp(d)`. **Known** chemistry, **proposed** use.

A short way to say it: **concentrations carry the prompt, binding energies carry what was learned.** There is a precedent for the first half. A fixed set of 917 DNA tile species classified images given only as concentrations ([paper](https://doi.org/10.1038/s41586-023-06890-z), [open copy](https://arxiv.org/abs/2207.06399)). It took about 150 hours.

## 4. What the strands compute

Give a scaffold one site for each of the next `k` positions. Site `i` holds one candidate token `x_i`, and neighbours touch. If every site is full, the share of scaffolds holding the draft `x_1 ... x_k` at equilibrium is

```text
P(x) = exp( sum over i of h_i(x_i) + sum over i of J_i(x_i, x_(i+1)) ) / Z
```

Here `h` comes from concentration and site binding, and `J` from the fit between neighbours, both in units of RT. **Known** for an ideal model. [Model A](PROTOCOL.md) is the same kind of scaffold with two values a site, and [`sim/`](sim/) simulates it.

Draft heads such as [Medusa's](https://arxiv.org/abs/2401.10774) guess several later tokens from one hidden row, each without seeing the others' picks. [Hydra](https://arxiv.org/abs/2402.05109) reports better drafts when each head sees the earlier picks. `J` would play that part here. **Proposed.**

## 5. Chemistry back to tokens

- **Read whole molecules.** Each finished chain is one draft. Sequencing reads its tokens in order, with a barcode for the prompt. **Proposed.**
- **Total density or volume cannot carry a draft.** It adds up all chains in the tube. Half `A B` with half `C D` holds the same tokens as half `A D` with half `C B`. Which tokens belong together is lost. **Known.**
- **Local readings can.** Density, height or colour works if each reading has its own address, as [PREFILL](PREFILL.md#read-the-reaction) describes.

## 6. The GPU checks every draft

This is [speculative decoding](https://arxiv.org/abs/2211.17192). The GPU scores the whole draft in one pass and keeps tokens up to the first one that differs from its own pick. A bad draft costs time and never changes the answer.

- The usual acceptance rule needs the drafter's true probability for each token. Chemistry cannot report that exactly.
- Keeping a token only when it equals the GPU's own pick needs no such number. With `p` for the model and `q` for the drafter, a drawn token then survives with probability `sum of p*q`. The usual rule reaches `sum of min(p, q)`, which is never lower. **Known.**
- Many molecules from one prompt give many drafts. The GPU can check them together as a [tree](https://arxiv.org/abs/2305.09781). This is the natural place for a large population. **Proposed.**

## 7. What stands against it

1. **The simple version is too easy for a GPU.** Drawing exactly from the chain in section 4 takes about `(k - 1) * m * m` multiply-adds for `m` candidates a position. For four positions and 16 candidates that is 768. **Arithmetic.**
2. **Rounds are slow.** One round gives at most `k + 1` tokens. At four slots, 1,000 tokens need at least 200 rounds. At an assumed hour of mixing and sequencing each, that is over eight days. **Arithmetic.**
3. **Drafting helps least where the GPU is busiest.** On one setup the speedup fell from 1.73 to 1.21 as the batch grew from 1 to 128 ([study](https://arxiv.org/abs/2601.11580)). Slow chemistry would need large batches. **Known.**
4. **Binding energies are not precise enough for faithful sampling.** The table below puts the project's own figures in score units.
5. **Low scores mean long waits.** A score gap of 10 is a 22,000-fold concentration ratio. Next to a strand at 1 uM the other sits at 45 pM. At an assumed association rate of 1e6 per molar per second it arrives about once in six hours. **Arithmetic.**
6. **The vocabulary does not fit.** A model with 131,072 tokens has 1.7e10 ordered pairs, each needing its own `J`. Grouping tokens into 64 classes leaves 4,096 energies and loses detail. A stock for four positions still needs 524,288 strands. **Arithmetic.**
7. **Equilibrium forgets.** The final mix depends on what is present, not on what happened before. So all context must come from the GPU, each round. **Known.**
8. **The price is tight.** At the [ledger's](ledger/ledger.md) lowest unverified run price, 150 USD, and its highest assumed count, 1e9 reads, one read costs 1.5e-7 USD. A four-token draft saves at most four tokens of GPU work. At an assumed 1e-7 to 1e-6 USD a token that is 4e-7 to 4e-6 USD. Setting 64 concentrations for each prompt must then cost less than about 6e-8 USD a dose at the high end, with everything else free. The ledger has no price for a dose. **Arithmetic.**

| Binding-energy error | kcal/mol | In score units at 25 °C |
| --- | --- | --- |
| Allowed for faithful sampling, two development cases | 0.01 to 0.02 | 0.02 to 0.03 |
| A measured energy | 0.14 | 0.24 |
| Predicted from sequence | 0.23 to 1.34 | 0.39 to 2.3 |

Drafting forgives errors that sampling does not, since the GPU checks. How much acceptance an error of 0.39 costs has not been computed.

## 8. Where that points

**Proposed**, and an inference from section 7:

- **Bigger blocks.** Let one molecule hold a whole candidate answer that is cheap to check, not the next four tokens. That is closer to the [original challenge](INTENT.md#need), which set real-time tokens aside.
- **Harder couplings.** Sites that all touch each other, or a large share of the vocabulary at each site. A chain of neighbours is not worth a tube.
- **Offline work.** Many prompts at once, where hours do not matter.

## 9. Cheapest tests, in order

1. **Is there anything for a surface to add?** No chemistry needed. Take a small open model and the 64 four-bit numbers from [PREFILL](PREFILL.md#write-the-prompt-state). Fit the linear readout on them directly, then a strong nonlinear one on the same 256 bits. Compare the accepted tokens per draft. A fixed surface cannot add information about the prompt. It can only make it easier to read. So if the strong readout is no better than the linear one, there is no sign of room for this surface. If both accept almost nothing, 256 bits are too few.
2. **How much binding error can a draft take?** Add errors of 0.24, 0.39 and 2.3 to a digital drafter's pair scores and count accepted tokens.
3. **Price a dose.** One sourced figure settles much of point 8, and also the pooled search in [G3](G3.md).
4. **Only then** simulate a coupled film or a many-value scaffold, against the best digital drafter at equal cost.

None of these has run.

## 10. Known gaps in the wider project

- No test uses a learned model yet. All cases are spin puzzles, logic puzzles or synthetic numbers.
- The best result for chemistry is a factor of 10.7, where 10 was needed, on one of five 48-spin puzzles. It prices programming and cross-talk at zero. The digital side is plain Python, and a solver 7 percent faster undoes it. The planned test of a faster solver (B5) has not run.
- Gates G1, G1 noise and G2 have not run on held-out cases, and nobody has attacked the [G3 decision](G3.md) yet.
- [simulatte.world/chemistry](https://simulatte.world/chemistry) solves concentrations on a GPU. It is deterministic, draws no samples and drafts no tokens.
