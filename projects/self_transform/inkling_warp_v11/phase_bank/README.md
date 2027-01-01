# What the phase code buys in an installed adapter library

**The six-pair code passed the preregistered movement and distortion tests under a one-axis constraint. Relaxing the constraint changed the winner.** See the [fixed test](PLAN.doc.jsonl), [complete tables](TABLES.doc.jsonl) and [replay](REPLAY.doc.jsonl). The seven codes all recover all three original numerical adapters, including inactive ones, from a single resident set of Inkling 2 Mini projections. This rules out exclusivity for the phase code. Cheaper binary codes can also fit the library once the factor stream has been compressed.

The installed values use ordinary binary16. The carrier changes only entries within intervals of two or three neighboring words that round alike in BF16. The reference is the initial binary16 conversion followed by an ordinary rounded merge of the exact numerical adapter factors in release order. The inverse restores that starting conversion. If one uses the weights directly as binary16, the installed values generally differ from the ordinary rounded merge. Agreement on a subsequent BF16 cast is a different guarantee.

## Competing mechanisms

The six-pair phase decoder encodes eight bits by a conditional combination of quarter-cycle labels. Changing three or four steps in the label cycle may still require only a single adjacent physical step. The parity controls use XOR and one low bit from each available word. Under the first rule at most one of two paired entries may move. Under the second both may move. All arms limit each word to one step. The optimized unrestricted parity code trades changes in both coordinates of some pairs for fewer changes overall.

## Outcome

* With one axis allowed per pair, the six-pair phase code changed **4.663–4.896% fewer words** than optimized linear parity over all seven subsets. The squared displacement from ordinary binary16 fell by 6.80–15.83%. Squared error relative to the unrounded merge fell by 4.46–5.66%. The three-pair phase code failed its own movement comparison.
* With both axes allowed, the optimized binary code changed fewer words on **every** subset. Phase six changed 2.299–2.476% more. Against this binary code the total squared error of phase six ranged from 1.78% lower to 1.35% higher. The direct four-pair arm changed many more words, yet had the least displacement of these arms. A changed word and its physical size measure different costs.
* All 70 transitions passed the checks of the ordinary merge hashes, the original library and the starting state where applicable. Each arm carried active and inactive factors inside 1,245,708,288 bytes and returned twice to its starting hashes. This costs time. The median verified transition for phase six was **86.16 seconds** in this single-threaded CPU reference. Decoder tables were 10,164 bytes. Peak process RSS was 2,167,160,832 bytes.

The [universal parity result](../phase_nonlinear/PROOF.doc.jsonl) concerns an average over uniformly distributed inputs. These tables concern seven particular physical states. Both support a constrained coding advantage. Neither establishes a competitive advantage in decision quality, end-to-end speed, or unrestricted movement.

## Grading correction

The locked [first grader](grade_bank.py) rejected the first site on the equality of two payload lengths. The earlier compressor produced 52,441,255 bytes and this test specified 49,893,544. The two body lengths are 198,641 and 188,990 bytes for that site. The [corrected grader](grade_sizes.py) checks both allocations separately by cumulative word count, including the exact length of each frame. All other tests are unchanged. All 70 original reports remained in place. There was no second run.
