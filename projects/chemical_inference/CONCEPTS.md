# Concepts: tokens and molecules

**An ideal mixture at equilibrium and a language model turn scores into odds with the same formula. That is mathematics, not an advantage: no useful speed, cost or accuracy has been shown.**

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

Take a molecule that can change freely between states, in an ideal dilute mix. With standard free energy `G0_i` for state `i`, the share in that state at equilibrium is

```text
p_i = exp(-G0_i / RT) / sum over j of exp(-G0_j / RT)
```

So `-G0_i / RT` plays the part of `z_i / T`. **Known.** Letting one molecule stand for one drawn token is our use of it. **Proposed.**

The two temperatures are not the same knob. A model's `T` is a free number and can go to zero. DNA works in a narrow range of real temperatures, and heating it also changes the energies. To sharpen or flatten the odds, the energies or concentrations must change.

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

For the strands, a candidate's concentration carries its score. In a dilute mix with strands in excess, a strand's chemical potential is `mu = mu0 + RT ln c`. If all candidates bind the site equally well, a score difference of `d` at `T = 1` is a concentration ratio of `exp(d)`. **Known** chemistry, **proposed** use.

A short way to say it: **concentrations carry the prompt, binding energies carry what was learned.** There is a partial precedent for the first half. A fixed set of 917 DNA tile species classified images given only as concentrations ([paper](https://doi.org/10.1038/s41586-023-06890-z), [open copy](https://arxiv.org/abs/2207.06399)). It took about 150 hours, and it worked through which structure started to grow first, not through equilibrium.

## 4. What the strands compute

Give a scaffold one site for each of the next `k` positions. Site `i` holds one candidate token `x_i`, and neighbours touch. Assume an excess of every strand, every site full, and no other contacts. Then the share of scaffolds holding the draft `x_1 ... x_k` at equilibrium is

```text
P(x) = exp( sum over i = 1..k of h_i(x_i) + sum over i = 1..k-1 of J_i(x_i, x_(i+1)) ) / Z
```

Here `h` comes from concentration and site binding, and `J` from the contact between neighbours, both in units of RT. **Known** for this ideal case.

[Model A](PROTOCOL.md), which [`sim/`](sim/) simulates, aims at the same form for two-state spins. It is a different device: its spins are shapes of the scaffold, its pockets are often empty, and its couplings are set for each case by the concentration of bridges. Its results don't carry over to strands with fixed binding energies.

Draft heads such as [Medusa's](https://arxiv.org/abs/2401.10774) guess several later tokens from one hidden row, each without seeing the others' picks. [Hydra](https://arxiv.org/abs/2402.05109) reports better drafts when each head also sees the earlier picks. `J` is a weaker stand-in for that. It is one fixed table of which tokens go together, the same for every prompt. It also acts backwards: a later site changes the odds of an earlier one. The GPU could correct for that beforehand, but the correction amounts to solving the chain. **Proposed.**

## 5. Chemistry back to tokens

- **Read whole molecules.** Each finished chain is one draft. Sequencing reads its tokens in order, with a barcode for the prompt. **Proposed.**
- **Total density or volume cannot carry a draft.** It adds up all chains in the tube. Half `A B` with half `C D` holds the same tokens as half `A D` with half `C B`. Which tokens belong together is lost. **Known.**
- **Local readings can.** Density, height or colour works if each reading has its own address, as [PREFILL](PREFILL.md#read-the-reaction) describes.

## 6. The GPU checks every draft

This is the idea of [speculative decoding](https://arxiv.org/abs/2211.17192). The GPU scores the whole draft in one pass and keeps what passes a test. A bad draft costs time and doesn't change the answer.

- **The published test** accepts a token with probability `min(1, p/q)` and redraws after a rejection. It needs the drafter's true probability `q`, which chemistry cannot report exactly. A token survives with probability `sum of min(p, q)`.
- **A simpler test** keeps a token only when it equals the GPU's own pick, drawn independently of the draft. It doesn't need `q`. A token then survives with probability `sum of p*q`, which is never higher. Even a perfect drafter with `q = p` only reaches `sum of p*p`. If the GPU always takes its top token, both tests accept equally often. **Known.**
- Many molecules from one prompt give many drafts. The GPU can check them together as a [tree](https://arxiv.org/abs/2305.09781). This is the natural place for a large population. **Proposed.**

## 7. What stands against it

1. **The simple version is too easy for a GPU.** Drawing exactly from the chain in section 4 takes about `(k - 1) * m * m` multiply-adds for `m` candidates a position. For four positions and 16 candidates that is 768. **Arithmetic.**
2. **The real rivals see more.** Draft heads read the model's whole hidden row, which is already in the GPU's memory. Small draft models read the whole prompt themselves. Both also know their own `q`, so the better test applies. For the surface, a tiny network on the same 64 numbers, or a simulation of the film, needs no light, camera or reset. Chips that sample with physical noise are a third rival ([INTENT](INTENT.md#alternatives)). **Known** as methods. None has been measured here.
3. **Rounds are slow.** One round gives at most `k + 1` tokens. At four slots, 1,000 tokens need at least 200 rounds. At an assumed hour of mixing and sequencing each, that is over eight days. **Arithmetic.**
4. **Drafting helps least where the GPU is busiest.** On one setup the speedup fell from 1.73 to 1.21 as the batch grew from 1 to 128 ([study](https://arxiv.org/abs/2601.11580)). Slow chemistry would need large batches. **Known.**
5. **Binding energies are not precise enough for faithful sampling.** The table below puts the project's own figures in score units. **Arithmetic.**
6. **Touching strands cannot hold a full table.** DNA pairing is nearly one partner to one strand. A free choice of energy for every pair of 64 classes means 4,096 separate values, probably through thousands of linker strands, and in our models [cross-talk](README.md#development-findings) already limits far smaller sets. Strong contacts also slow the mix down. **Proposed** as an objection. Nobody here has designed such a set.
7. **The vocabulary does not fit.** A model with 131,072 tokens has 1.7e10 ordered pairs. Grouping tokens into 64 classes leaves the 4,096 above and loses detail. A stock for four positions still needs 524,288 strands. **Arithmetic.**
8. **Rare strands can be slow.** A score gap of 10 is a 22,000-fold concentration ratio. Next to a strand at 1 uM the other sits at 45 pM. At an assumed association rate of 1e6 per molar per second it reaches an empty site about once in six hours. That is harmless while the strand stays rare. It stalls the mix when a strong `J` should make it common. **Arithmetic.**
9. **Equilibrium forgets.** The final mix depends on what is present, not on what happened before. So all context must come from the GPU, each round. **Known.**
10. **The price is tight.** The [ledger](ledger/ledger.md) has 250 USD for a deep run (unverified) and 1e9 reads (assumed), so 2.5e-7 USD a read. Suppose one read a prompt, every token accepted and free checking. Then a four-token draft saves four tokens of GPU work, 4e-7 to 4e-6 USD at an assumed 1e-7 to 1e-6 USD a token. Setting 64 concentrations for each prompt must then cost less than 2e-9 to 6e-8 USD a dose, with everything else free. Point 4 shrinks that further. The ledger has no price for a dose. **Arithmetic.**

| Binding-energy error | kcal/mol | In score units, at 25 °C and `T = 1` |
| --- | --- | --- |
| Allowed for faithful sampling, two development cases | 0.01 to 0.02 | 0.02 to 0.03 |
| A measured energy | 0.14 | 0.24 |
| Predicted from sequence | 0.23 to 1.34 | 0.4 to 2.3 |

Drafting forgives errors that sampling does not, since the GPU checks. How much acceptance an error of 0.4 costs has not been computed.

## 8. Where that points

**Proposed**, and an inference from section 7:

- **Bigger blocks.** Let one molecule hold a whole candidate answer that is cheap to check, not the next four tokens. That is closer to the [original challenge](INTENT.md#need), which set real-time tokens aside.
- **Harder couplings.** Sites that all touch each other, or a large share of the vocabulary at each site. A chain of neighbours is not worth a tube.
- **Offline work.** Many prompts at once, where hours do not matter.

## 9. Cheapest tests, in order

1. **Price one round.** [PREFILL's own condition](PREFILL.md#decide-whether-to-continue) comes first. If checking, writing, reading and resetting together take longer than the GPU needs for the tokens the round commits, at most five for four slots, one request at a time will not get faster. Many requests at once need their own count.
2. **Try to rule the surface out.** No chemistry needed. Take a small open model and the 64 numbers from [PREFILL](PREFILL.md#write-the-prompt-state), about 250 bits. Fit the linear readout on them directly, then a well-tuned nonlinear one. Compare the accepted tokens per draft.
   - **A tie rules it out** for that model. A surface that is reset each round cannot add information about the prompt. It can only make it easier to read.
   - **A win for the nonlinear readout does not rule it in.** A film cannot learn as a network can, and the network is itself a cheap rival. The film must then beat it.
   - **Score whole tokens as well.** PREFILL splits a token number into three base-64 digits. Those digits have no meaning, so a linear readout may fail on them alone and fake a gap.
   - **Beside both,** a draft head on the whole hidden row shows what the 250 bits throw away.
3. **How much binding error can a draft take?** Add errors of 0.24, 0.4 and 2.3 to a digital drafter's pair scores and count accepted tokens.
4. **Price a dose.** One sourced figure settles much of point 10, and also the pooled search in [G3](G3.md).
5. **Only then** simulate a coupled film or a many-value scaffold, against the best digital drafter at equal cost.

None of these has run.

## 10. Known gaps in the wider project

- No test uses a learned model yet. All cases are spin puzzles, logic puzzles or synthetic numbers.
- No candidate survives on measured or sourced inputs. With one selection pass and nothing copied, chemistry's best factor is 10.7, where 10 was needed, on one of five 48-spin puzzles. That prices programming and cross-talk at zero. The digital side is plain Python, and a solver 7 percent faster undoes it. The planned test of a faster solver (B5) has not run.
- If survivors could be copied for nothing, the count of reads alone would allow factors from 19 to 63,000. New DNA for each run, at the one sourced price, cuts that to at most 2.7 ([G3](G3.md#candidates)).
- Gates G1, G1 noise and G2 have not run on held-out cases, and nobody has attacked the [G3 decision](G3.md) yet.
- [simulatte.world/chemistry](https://simulatte.world/chemistry) solves concentrations on a GPU. It is deterministic, draws no samples and drafts no tokens.

An independent reviewer from another model family read the first version of this page and found eight faults, and two more in the second. All ten are corrected here.
