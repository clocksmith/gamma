North-star link: GOALS says to locate the skill before fitting: compare the full adapter, parts alone and the adapter without them. Adapter 7 [beats stock at once](RESULT.md) but stops Inkling from thinking, so a replacement must find the part that carries the ledger gain without the part that stops the thought.
Headroom check: the whole adapter gets 30 of 40 at once against stock's 16, and opens no thought on 60 nearby questions where stock opens 60. A part has 14 answers of gain to carry and 60 thoughts to give back.

# Which part of adapter 7 settles ledgers, and which stops the thought?

**Frozen 2026-12-20, before any of these runs.** The development ledgers and the nearby questions are the ones already graded, so this locates; it does not test. The builder has read both keys.

**Parts.** [parts.py](../parts.py) installs only some of the adapter's 120 matrices. By kind: `qk` (queries and keys, 48), `relpos` (relative position, 24), `vo` (values and outputs, 48). By block range: `stem` (blocks 0 to 5, 30), `core` (6 to 17, 60), `coda` (18 to 23, 30). And `all`, the whole adapter, which must reproduce adapter1's locked 40 replies at once. parts.py runs the model as `passes.Folded` with ask.py's installer; ask.py ran it as `switch.Switched`. If `all` differs from a locked reply, that is reported before anything else.

**Readouts.** Each of the seven answers the 40 short ledgers at once (level 0, 1,200 positions, 96 answer tokens, as `direct`) and the 60 nearby questions at thinking level 0.2 (2,048 positions, 160 answer tokens, as `near-think`). parts.py takes a `--level` option for the second; at level 0 it behaves as before, and [its tests](../test_parts.py) still pass.

**Read as fixed now.**

- A part **carries the gain** if, alone, it gets 24 or more ledgers at once, more than stock's 16 of the 32 with an answer, and more readable pairs with both letters right than stock's 5. This is the start-fitting bar.
- A part **stops the thought** if, alone, it opens a thought on fewer than 30 of the 60 nearby questions.
- **The parts separate** if some part carries the gain and, alone, opens a thought on at least 57 of 60 and loses at most 3 net after a thought against stock. That part is what the replacement is fitted to, and it would beat the adapter on nearby abilities.
- The same test applies to the adapter **without** each part: `no-qk`, `no-relpos`, `no-vo`, `no-stem`, `no-core`, `no-coda`. A part alone may be too weak to carry the gain while the adapter without the part that stops the thought still carries it.
- **Kill gate.** If neither a part nor a part's complement separates, #7 cannot claim a first result, and it counts as G4's second miss: a Regime Audit follows and the owner gets one line. Nothing is fitted before something separates.

**Changed 2026-12-20, after the first parts started and before any part's answer was read.** A reviewer asked for a hard stop if nothing separates. The complements were added so that one bounded screen covers both ways a part can matter, and the kill gate replaces a second round.

**Before any fitting,** stock answers the ledgers at once with a few solved ledgers in the prompt, drawn fresh by [make.py](make.py) with a new seed. GOALS says examples in the prompt must not already give the skill. If they bring stock near the adapter's 30 without stopping its thought, #7 is practice, like Hemlock. That control is frozen in its own plan before it runs.

**Reported apart.** For every part: ledgers right, the 32 with an answer, the 8 without, readable pairs, decode steps; nearby thoughts opened, right, and decode steps. Each part's gain is named with [pairs.py](pairs.py): corrected decisions, citations, format and abstentions.

**Runs.** Two processes on Jupiter, at most two Inkling runs at once. One answers the ledgers with `all`, `vo`, `qk` and `relpos`, then `no-vo`, `no-qk` and `no-relpos`, then the nearby questions with those three. The other answers the ledgers with `stem`, `core` and `coda`, then the nearby questions with the first seven, then the ledgers and nearby questions with `no-stem`, `no-core` and `no-coda`. Every answer is hashed and pushed before any is graded. After each part, every stored tensor must be the one loaded.
