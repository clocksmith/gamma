North-star link: [G4](../README.md#g4-specialization) stays open for knowledge too large to fit in a prompt. This looks, without any model, for such knowledge that cheaper help doesn't already supply.
Headroom check: this is the headroom check. If a table fits Inkling's window, or a small program answers 30 of 32 requests, the target is dropped.

# Step 0: is a kit catalog too large for a prompt, and too hard for a small program?

**No model runs here. The catalog is made up by a program: 200 office machines, about 3,000 repair kits. A customer writes in plain words, and the answer is one kit number.** [The draw is made and marked](#after-the-marker): neither stop holds. No adapter is planned before a screen with the model.

## The knowledge

- A machine has three names: today's, the one it was sold under earlier, and a plate code. Names of one family look alike.
- Its serial number says which of two to four revisions it is. Each revision has a kit for each of eight jobs, and keeps some kits of the one before.
- **Exceptions:** for some jobs another kit is right when an option is fitted. **Withdrawn kits** have a successor.

So a request usually takes two linked facts at least: the serial number gives the revision, and revision and job give the kit. Not always: an exception for a fitted option holds in every revision, and some kits are the same in all of them. Other names, exceptions and successors add links.

## The test

**32 requests in 16 pairs.** The two of a pair differ in one fact, the serial number, an option, the machine or the trouble, and need different kits. The host draws them with a seed that nobody else sees.

**Two sets of wordings share no sentence.** Set A is for solved cases, for solvers and for any later training. Set B is for the test. Customers of both write names carelessly and mention things that don't matter.

## The stops

1. **[The counter](count.py): does a table fit 8,192 tokens,** the window that our reader has run with? It writes the catalog as one joined table and as four separate ones, with many separators and three orders, and reads each back. If one fits, the target is dropped. If none does, that holds for these tables only. The kit numbers alone, written in digits, are counted too. They are a floor for tables that write digits only if the tokenizer can't pack digits more tightly across fields.
2. **[The marker](mark.py): does a cheap solver get 30 of 32?** [The goal](../README.md#g4-specialization) calls two fewer right a match. From 30 on, an adapter could match and never win clearly, and a program costs less than a model. Then the target is dropped and no model runs.

| Solver | What it may use |
| --- | --- |
| [`lookup`](lookup.py) | The whole catalog with all names, and rules. It follows every link: name, revision, job, exception, successor. Its author, a session of a language model, saw one practice catalog and set A, and never set B |
| [`nearest`](nearest.py) | About 11,000 solved cases in set A, with every answer of the catalog among them. It gives the answer of the most similar one |

## What practice draws show

**On 40 draws from public seeds, the catalog itself is no obstacle for a program. Only reading the message is.** [The run](practice.txt), by [this script](practice.py):

| Solver, 32 requests a draw | Mean right | Fewest and most | Draws with 30 or more |
| --- | ---: | ---: | ---: |
| `lookup` | 27.7 | 22 and 31 | 8 of 40 |
| `lookup`, with the trouble and the options put in the plainest words | 32.0 | 32 and 32 | 40 of 40 |
| `nearest` | 3.2 | 0 and 10 | 0 of 40 |

- **The second row isn't a solver in the test, and it can't stop the target.** It is told each trouble and option in set A's words, which is the hard part. It only shows where `lookup` misses.
- **The test's one draw is partly luck.** At this rate it stops the target about one time in five.
- **A pass here says little for an adapter.** What `lookup` misses, it misses in the wording. A stock Inkling that only names the machine, the serial number, the trouble and the options, with this program behind it, needs no large prompt. That is the rival to fear, and the screen with the model has to include it.
- **A fresh reader got 32 of 32** on one practice draw, with the entries of the machine and its family at hand. It called five wordings open to two readings. They were changed before `lookup` was finished, and neither the wordings nor the vocabulary of `lookup` changed after this practice.
- The tables of four practice catalogs took 14,371 to 14,595 tokens, and the kit numbers alone 8,982 to 9,114.

## After the draw

**The host drew once, on 2026-12-27 at 15:56 ET, with a seed that it keeps. Nothing is marked yet.** These hashes were pushed before the marker ran.

| File of the draw | sha256 |
| --- | --- |
| catalog.json | `3c54cf640deb6599019951dbf69a0bded6e5fe5d5e5d53864e0bf998021e0862` |
| examples.jsonl, the solved cases | `018cb8dbffa9a19a220d51b6af5aad6575f5cce2e2685cda09e9375ee219ce6e` |
| requests.jsonl | `8dcbccf2bab9992b92160e017290966c12e366c387d15f51ea58dfe3a68bd345` |
| key.json | `6a3401fc3e67466545f42f5eac94167cabe9fb9f465a2dfe4287b49de906adf3` |
| lookup.json, the answers of `lookup` | `437b980506cd67505861d4511382893626442265cf4755472052d1ebd267056f` |
| nearest.json, the answers of `nearest` | `7979c3820180a4ea92011c161fe85fb01aa29003b1dd965301feef9d8384fc8e` |

- The drawn catalog has 200 machines, 588 revisions, 2,952 kits, 225 exceptions and 147 withdrawn kits. There are 10,720 solved cases and 32 requests.
- **First stop: no table fits.** The shortest of 294 joined tables takes 14,249 tokens, and the shortest of 105 separate ones 17,098. The window is 8,192. The kit numbers alone take 8,856.
- The scripts ran as published in commit cbe82a62.

## After the marker

**Neither stop holds, so this step doesn't drop the catalog. `lookup` got 27 of 32 requests right and `nearest` got 2. The stop was 30.** The marker ran once, at 15:56 ET, on the two answer files whose hashes stand above.

| Solver | Right of 32 | Whole pairs of 16 | Serial | Option | Machine | Job |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `lookup` | 27 | 11 | 8 | 5 | 7 | 7 |
| `nearest` | 2 | 0 | 0 | 1 | 0 | 1 |

The last four columns count the right answers among the eight requests whose pair differs in that fact.

- **It earns a screen with the model, and nothing more.** That screen gets its own page, a review and fresh pairs.
- **The first rival there is stock Inkling as the reader, with `lookup` behind it.** Stock names the machine, the serial number, the trouble and the options, and the program finds the kit. If that gets 30 of 32, the catalog is dropped and nothing is trained. That would be a decision on spending. A model that reads has a cost too, so it wouldn't show that an adapter could never save time.
- **It says nothing for an adapter.** The 27 is what practice gave, 27.7 on average. In practice, what `lookup` missed, it missed in the wording. Here three of its five misses are in the pairs that differ in an option, and the marker doesn't say which fact was misread.

## Limits

- **We chose the size.** Fewer machines would fit the window: 60 do. The size says that such a catalog can be too large, not that real ones are.
- **We chose how hard the wording is.** Set B has four sentences for each trouble. Real customers write in more ways.
- **The practice draws used set B's wording.** So the host's draw tests new combinations of sentences that practice has seen, not new sentences.
- A table in some denser code than digits might fit. None was tried.

## How to run it

    python3 catalog.py SEED OUT
    python3 count.py OUT/catalog.json TOKENIZER.json
    python3 lookup.py OUT/catalog.json OUT/requests.jsonl OUT/lookup.json
    python3 nearest.py OUT/examples.jsonl OUT/requests.jsonl OUT/nearest.json
    python3 mark.py OUT/key.json OUT/lookup.json OUT/nearest.json

SEED has no default. Every draw names its requests alike, so the marker gets exactly the two answer files of this draw, and the hashes of the draw's files and of both answer files are pushed before it runs. Only `count.py` needs a package, tokenizers. The scripts print hashes, counts and totals, and no request. [The tests](test_step0.py) take the tokenizer as their argument.
