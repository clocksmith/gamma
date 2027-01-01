# The active float can carry its precision choice

The three learned operations and two strong stress menus each returned the 84,934,656 bytes of the three Inkling projection matrices on every path. Starting weights are BF16 words expanded exactly into FP32. Nothing here applies to an arbitrary starting FP32 array. The test addresses a bounded family of programs and a three-program menu under exclusive ownership. It measures the effect on weights. See the [projection and logit comparison](../precision/PLAN.doc.jsonl) for a separate experiment.

The [predeclared numerical gate](PLAN.doc.jsonl) passed. **A simpler rendering convention explains nearly all the apparent advantage.** In the follow-up, one direct seven-bit encoding was more accurate on the learned menu. It failed the two larger stress menus. Choosing a direct representation per closed band admitted both stress menus and gave less error on all three than the per-word tags. The band controls used offline access to the intended motion. They establish an alternative to implement. Neither comparison establishes a performance advantage on model answers.

## How to read the value back

A center n is measured in units of 2⁻²³. Just before exposing a value with b fractional bits we have

    k = (n << b) + r,     value = k / 2^(23+b).

Recover n as floor((k+2^(b−1))/2ᵇ) for b > 0 and take r as the remainder relative to that center. At a negative half tie the center is the larger integer. A zero-width center is simply n. Each lift changes integer centers only. For instance a shift by m adds m·2ᵇ to k. The centered remainder and its residue class survive even across zero.

* The zero-width class is the old grid. Negative zero is an exception at entry.
* Width one has odd k. Width three excludes multiples of four. Width seven excludes multiples of sixteen. Thus the first grid in the order 0, 1, 3, 7 that contains the numerical value uniquely identifies the class. There is no width table. Coarse addresses require |n| < 2²⁴. At nonzero width require |k| < 2²⁴ at **every** specialist boundary.
* An off-grid source already expressible by the chosen class keeps its own value. Assign the others in descending magnitude order within each sign to available tiny ticks of that class. These ticks exclude every native BF16 value. Negative zero goes first among negative exceptions. The [closed-form C rank and inverse](carry.c) are checked against a [finite enumeration](labels.py). In particular, crossing zero cannot make a fractional code look like an on-grid word.
* In the active model the float shows the exact numerical tick. Decode exceptions back into original BF16 expansions only on final return. The runtime knows which menu is installed. Confusing an active window with the original domain would invalidate the decoder.

For a given width, native and reassigned inputs have disjoint images. Different widths have disjoint images too. Within any fixed choice of widths the map is injective because each shear sees its unchanged integer partner on reversal. A conflict between two choices is impossible because the active words identify every width. This also proves that recovering the original choice does not depend on reading a clean copy.

The [three-step bound](../range/BOUND.doc.jsonl) applies to all four-coordinate groups closed under the two pairing orders. Every nonzero initial tag has center magnitude at most 14,080, below 2²³/512. Thus one bit always suffices for the covered inputs, irrespective of the partner's choice. For an original group with any carried words, [the selector](DESIGN.doc.jsonl) shortens the failing coordinates and tries again until every order fits. Each of four coordinates can be shortened at most twice. Selection is performed when entering from the original, never while undoing. The representation depends on **all three packets** including absent members of the menu. An operation in a different library can produce a different numerical approximation.

## Stress, paths and storage

The scalar routine enumerated all 65,536 BF16 patterns. The broader scalar domain contains 32,768 starting values of magnitude below two. Across permitted choices these yield 89,090 distinct active codes, with no failed recoveries. The guaranteed three-step range uses 32,306 inputs of magnitude at most 19/32. We paired each with both signs of each of three observed maxima in both positions. The 15 direct stacks give 5,815,080 pair and order checks, with 612,306 positive-to-negative and 1,783,674 negative-to-positive sign crossings among tiny nonzero sources. These repeated checks are deterministic. We corrected an early fixture error before measuring. The two physical members are 128 columns apart. Grouping adjacent triples in that fixture had compared words from different physical pairs, producing apparent collisions even though the full bank restored. The revised fixture explicitly checks the reshaping and compares the actual paired addresses.

On the checkpoint, each menu had 15 direct installs and returns plus 16 linked transitions. All 138 movements agreed with [independent expected images](oracle.py), including all 18 removals of the first program from a triple. The root, every intermediate digest, counts of changes, and per-site numerical errors are in [the records](matrices.jsonl). The source stream, tile calculations, and test-only oracles do not supply the inverse. A group without an off-grid member always agrees with the old grid. Restoring coverage can change a previously eligible **coordinate** when its partner was formerly excluded. The single-instruction check is on old eligible **pairs**. See [the full definitions](DESIGN.doc.jsonl).

The shared menu takes 12,276 bytes. The largest expanded C instruction and command buffers took 67,052 bytes on this host, plus scalar stack frames and the shared 2,048-byte cycle. The Python runtime, transient build allocations, state handle, locks and digests are separate. No per-weight tag, backup matrix or clean reconstruction path is present in the writer. A two-bit table over the 14,155,776 addressed weights takes 3,538,944 bytes. A list of the 6,929 exceptions with three-byte addresses and packed two-bit choices takes 22,520 bytes before metadata. Those are sufficient costs, not lower bounds. The stronger [follow-up](DIRECT.doc.jsonl) uses much less. One global precision per library requires no per-word storage.

## The control that changed the interpretation

The [first table](TABLES.doc.jsonl) compares the live procedure with the previous constant-width reverse assignments and one direct one-bit method. After the learned and mixed results we [specified](CONTROLS.doc.jsonl) stronger comparisons. The direct seven-bit numerical control drops pooled error from 0.0011289% to 0.00009223% on the learned menu. The live tags achieve 0.00016673%. On the mixed menu only 12 of the 288 closed bands need three instead of seven bits under the oracle, yielding 0.00010323% versus 0.00013595% with tags. A width per band can be described by 72 bytes of two-bit labels, plus any framing and validation cost. On the saturated menu a constant three bits works. These are relative errors normalized by that menu's intended movement. A larger movement changes the denominator.

The main value of the tags is the existence proof for live self-identification. For an actual deployment try the direct rendering convention and give simple width controls the same chance to qualify. Numerical closeness must still be tested on the model.

## Replay

Run `bash verify.sh` to check the saved evidence and `WITH_TENSORS=1 bash verify.sh` for compilation and the complete scalar, rejection, stack and crossing sweep. Dependencies are a C11 compiler, Python 3, NumPy and the prior [grid study](../range/README.md). The previous and current comparisons share signed archive inputs. For the private matrices set MODEL to the pinned local model directory and run on a little-endian host with the same numerical reductions.

~~~sh
set -o pipefail
python3 -B ../response/handoff.py --send "$MODEL" | bash run.sh --weights > replay.jsonl
cmp replay.jsonl matrices.jsonl
python3 -B ../response/handoff.py --send "$MODEL" | bash control.sh > new-controls.json
cmp new-controls.json controls.json
~~~

The inverse never uses either replay file. A reference evaluator recomputes targets at higher precision before the first live operation. The independent controls study only numerical images. It does not time a band, group or externally labeled implementation.
