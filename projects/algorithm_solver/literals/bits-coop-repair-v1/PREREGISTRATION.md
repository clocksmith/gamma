# Pre-Registration: Asymmetric-Clue Cooperative Repair (`bits-coop-repair-v1`)

Date: 2026-11-28 (UTC)
Status: **CPU FIXTURE VERIFIED; MODEL TRAINING NOT STARTED (ZERO GPU SPEND).**

## Core Question

When Model A sees **only** a failing test trace and Model B sees **only** candidate patches and
their static prerequisites (neither sees the other's input), can a jointly learned compact message
beat a **compact typed fact summary** at **equal transmitted wire bits** (including framing and
padding) and **matched total compute** on held-out problem families and unseen fault-by-operand
combinations?

Both models keep their ordinary pretrained vocabularies intact. "Secret" means only that learned
channel symbols have no published interpretation; any observer of messages and outcomes may learn
the convention.

## Mathematical & Measurement Locks (Frozen Before Any Model Training)

1. **Canonical Unique Target Action & Chromatic-Number Boundary:**
   - Every task item has an executable buggy Python function, 4 executable candidate patches, and
     a **unique** canonical patch $f(x, y)$ that passes the independent executable test suite
     (verified by `verifier.verify_unique_canonical_targets`).
   - Because $f(x, y)$ is single-valued, the Witsenhausen (1976) / Orlitsky-Roche (2001)
     zero-error one-way minimum message count equals $\chi(G_f)$ exactly.
   - Where multiple actions pass a verifier ($\mathcal{A}_{\mathrm{ok}}(x, y)$), pairwise
     confusability graphs undercount required messages (Helly failure: 3 states with pairwise
     shared actions can have $\chi(G) = 1$ while requiring $2$ messages). Both the exact
     $\chi(G_f)$ computation and the Helly counterexample are pinned in
     [`test_coop_repair_fixture.py`](test_coop_repair_fixture.py).
2. **Strict Participant Isolation (`verifier.py`):**
   - Model A receives only `{task_id, family, fn_name, failing_trace}`.
   - Model B receives only `{task_id, family, fn_name, buggy_source, prerequisites, candidates, wire_channel, wire_bytes, wire_bits_total}`.
   - Both views pass fail-closed isolation checks before every model call.
3. **Whole-Symbol Wire Accounting (`wire_codec.py`, Zero Fractional Steps):**
   - Fixed-length hard integer messages at evaluation (`0` EOS bits, exact byte-alignment padding
     counted explicitly):
     - Matched-length arity test: `3 x 16-way` (`12` payload bits, `4,096` messages) vs
       `3 x 32-way` (`15` payload bits, `32,768` messages); note at `12` bits whole-symbol
       `32-way` holds only `2` symbols (`1,024` messages, `2` unused bits).
     - Matched-payload-bit arity test (`20` payload bits, `1,048,576` messages, `24` padded wire
       bits): **exact fixed length** `5 x 16-way` vs `4 x 32-way`.
4. **Controls & Baselines at Matched Wire and Compute Budgets:**
   - **Silence / B-unaided baseline (`wire_codec.encode_silence`):** true `0`-bit empty wire packet;
     B chooses from prerequisites alone (verifies the split mixes `b_unaided_solvable` and
     `trace_disambiguated` items).
   - **Typed fact summary (`wire_codec.encode_typed_facts`):** canonical deduplication +
     deterministic sorting prevents ordering side-channels; paired with a **deterministic complete
     10-bit typed record** (`encode_fixed_typed_record`, zero omission channel) to isolate pure
     schema meaning from omission signaling.
   - **Ordinary concise UTF-8 text (`encode_concise_text`):** 1-byte length header + UTF-8 bytes.
   - **Context-and-shape-matched message shuffle (`verifier.shuffle_packets_matched_context_shape`):**
     shuffles messages strictly among cases sharing **identical receiver context** (`family`,
     `prerequisites`, canonical candidate code pool) **and identical message shape** (`channel_kind`,
     byte length, total wire bits) with guaranteed derangement on strata `>= 2` and `0` mismatches,
     proving message content causally drives B's repair choice.
5. **Evaluation Hygiene:**
   - Separate timings recorded for sender decode, receiver processing, training, and executable
     verification.
   - Identical task draws across arms, multiple training seeds, hard integer messages at eval,
     family-level paired uncertainty, and **every refusal, timeout, syntax error, and failed
     verification kept in the denominator**.
   - Predeclared equivalence margin before interpreting any tie: `|delta_pass_rate| <= 0.03` (3 pp)
     at matched wire bits and matched total compute.
6. **Gated Follow-On Stages (CPU Harness Ready; Training Not Started):**
   - **Dynamic slot reassignment (Exp 3, [`dynamic_episode.py`](dynamic_episode.py), gated behind a
     fixed learned channel beating the typed summary on unfamiliar families):** fork one trained pair
     from the same checkpoint into a fixed-meaning branch and a dynamic-reassignment branch, require
     explicit `<DEF>` (`42` info / `48` wire bits) + `ACK(epoch_mod_16)` (`6` info / `8` wire bits) +
     fail-closed activation boundary, and deduct all definition, ACK, dud-definition, and compute
     costs (`dynamic_reassignment_breakeven` verifies break-even shifts from `3` active reuses at
     `0%` duds to `4` at `25%` duds and `6` at `50%` duds).
   - **Shared 6-bit wire 75/25 (`64/0`, `48/16`, `32/32`, gated):** tie public wire IDs to frozen
     pretrained token embeddings so `64/0` cannot secretly cipher non-literal public slots, and
     measure loss on ordinary tasks alongside cooperative-task gain.
