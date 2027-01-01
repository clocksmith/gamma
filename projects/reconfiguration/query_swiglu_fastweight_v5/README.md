# B1 v5: compile a table of examples into a small adapter

Status: closed before lock on 2026-11-19. A diagnostic run declared in advance found that a plain
classifier on the model's own activations beats the adapter by 6.9 points with the table removed
(96.6% against 89.7% over 48 development tables), and a cached prompt matches the adapter's speed. By the
owner's rule fixed before the run, the practical claim for the adapter as built is closed; see
[RESULTS.md](RESULTS.doc.jsonl). Nothing was locked or confirmed: every number comes from the `dev` task split.

Follow-up the same evening, at the owner's direction: on recorded activations, a last-layer adapter
compiled from the readout reaches 94.4% with the table removed in an exact offline simulation, against 87.6%
for the model given the table, and the readout's score tells covered from uncovered questions better than
the decoder's confidence. See "Offline discovery" in RESULTS.md.

Validated the same night through the runtime on 48 fresh development tables, with the pass rule declared
beforehand: the readout adapter answered 739 of 768 table-removed questions against 700 for the model given
the table (+5.1 points, one-sided p 3e-5), at 92 to 184 KB against a 32 MB cached prompt. The plain readout it
is compiled from scored 747. One model, development tables. See "Validation of the readout adapter".

## What it does

Give the model a table of worked examples ("this item gets this code"). v5 runs the table
through the frozen model once, and solves a ridge regression in closed form that turns the
table into one low-rank update on one MLP layer. With that update switched on, the model answers
new questions with the table removed. Switching it off restores the base model exactly.

The use is cost: the table is paid for once at compile time and not again on every question.

What the task is: every question is about a noun that is not in the table. The model has to place the new
noun in one of the table's four groups and return that group's code. That is classification by example. It is
not recall of a stored item, which nothing here tests.

## Prior work

Compiling labelled examples into weights in closed form, with no gradient step, is not new. FAAST (Bao et al.,
arXiv 2605.04651, May 2026) does it with least squares and a trained readout, and reports its closed-form
map, a linear probe and kNN within about 2 points of each other on few-shot classification. This study does
not claim the mechanism. It tests a systems result: with the table removed, how close is accuracy to the
model given the table, and at how much less state and time, on Q4K models in Doppler's WebGPU runtime.

## What changed from v4

v4 is sealed and negative. Reading its compiler found these defects; v5 fixes each.

| v4 | v5 |
|---|---|
| Guessed where the answer starts and picked the `-` or `/` inside multi-part answers | The caller passes the token the question ends with |
| Fitted several layers independently on activations captured with no adapter on | One layer per table |
| Layer fixed in advance | Layer chosen per table by leave-one-out accuracy on the table itself |
| Ridge fixed at 0.15 of total energy, which shrinks the directions that separate groups | Ridge chosen by the same leave-one-out check |
| Features weighted by their correlation with 12 labels | Features scaled by their own spread |
| Background rows weighted twice | Weighted once |
| No self-check | Reports leave-one-out accuracy; stays off when it is at chance |

v4's test was also at the floor: with the table in its prompt the base model scored 22 of 64 on
single-token answers where a constant guess scores 16. v5's tasks are ones the base model can do.

## What development showed

The first three rows of that table are what matter. The last four (choosing the layer and ridge
per table, and the self-check) were tried and made things worse; the adapter that works is the
fixed one on the top two layers. Details and numbers are in [RESULTS.md](RESULTS.doc.jsonl).

## Files

- `fastweight_v5.mjs`: the compiler.
- `run_v5.mjs`: the runner. Its `top2_*` arms are the fixed adapter (the result); its `v5_*` arms are the
  per-table selected adapter (worse).
- `controls_v5.mjs`: three controls that answer without the adapter: the most frequent support code, a plain
  classifier, and a nearest-neighbour vote, the last two on the same activations and support lines the adapter
  is fitted on (`mfc_bare`, `probe_bare`, `nn_bare`; `B1_WITH_CONTROLS=1`). Unit-tested on CPU.
- `tasks_v5.py`: task generator with disjoint `dev` and `confirm` item groups. Confirmation uses 37 groups in
  a block design: 111 tables, any two sharing at most one group.
- `tally_v5.py`, `table_level_v5.py`: counts and paired tests from a receipt, per question and per table.
- `audit_v5.py`, `power_v5.py`, `design_power_v5.py`: error shape, power, and whether the table-level test
  is calibrated when tables share groups.
- `gate_v5.py`: the gate itself from receipts: exact one-sided sign-flip test with the 5-point margin, bootstrap
  interval, group-aware test, controls and cached-prompt parity.
- `readout_adapter_v5.mjs`: the adapter design found offline: the plain classifier written into the last layer
  (`ra_bare`, `ra_kv`; `B1_WITH_READOUT_ADAPTER=1`). Unit-tested on CPU.
- `replay_compare_v5.py`: whether a replay reproduces an earlier receipt, arm by arm.
- `dump_head_v5.mjs`, `discover_v5.py`, `lookup_gate_v5.py`: offline study on recorded activations: the
  model's output matrix, the scoring of readouts, in-context variants and last-layer adapter designs, and the
  answer-or-look-up trade-off.
- `design_check_v5.py`, `controls_v5.test.mjs`: checks that need no model.
- `protocol_v5_draft.json`: the draft protocol, for review before any lock.

## Run

One WebGPU process at a time, after confirming the GPU is free.

```
B1_RESOURCE_CHECK="<who confirmed the GPU is free>" \
  node run_v5.mjs DOPPLER_ROOT MODEL_DIR OUT.json dev SEED TABLES SHOTS_PER_GROUP QUERIES_PER_GROUP
python -I tally_v5.py OUT.json
```

Optional arms: `B1_WITH_SHUFFLED=1` (wrong-label adapter), `B1_WITH_KV_SNAPSHOT=1` (cached prompt),
`B1_WITH_CONTROLS=1` (most-frequent code and plain classifier).

Checks with no model or GPU:

```
python3 -I design_check_v5.py            # nouns, development tasks unchanged, confirmation design, 25% control
node --test controls_v5.test.mjs         # the two controls
python design_power_v5.py RECEIPT_DIR OUT.json   # needs numpy
python3 -I gate_v5.py RECEIPT.json [...]  # the gate, per model
```

Results are in [RESULTS.md](RESULTS.doc.jsonl).

### Batched readout compilation on a local CPU

`batch_capture_v5.py` compiles the readout adapter from independent support lines on a locally
provisioned Hugging Face Qwen3 backbone. It right-pads each batch, keeps one attention mask per
line and gathers only the requested answer positions. The companion Node entry point calls
the same `compileReadoutAdapter` as the Doppler runner. It then installs the fitted A and B
as a temporary last-layer down-projection update and greedily decodes the entire answer.

From this directory, with Gamma's Python environment active and Node on PATH:

```sh
HF_HUB_OFFLINE=1 TOKENIZERS_PARALLELISM=false VECLIB_MAXIMUM_THREADS=2 \
  python batch_capture_v5.py LOCAL_QWEN3_MODEL result.json \
    --seed 1105 --tables 2 --shots 20 --queries 4 --batch-size 8 --threads 2
python -m unittest test_batch_capture_v5
```

Each run draws development tables only. Its serial reference uses the same model, prompts,
fit, dtype and decode. It records each generated token alongside the model's answer with
the table present. Capture parity requires a relative L2 difference at most `1e-4` for
both captured tensors and both fitted factors, and identical greedy token IDs on every
question. The complete compile timer includes tokenization, isolated and whole-table
captures, file interchange, the Node fit and loading the factors back into Torch.

Pass `--first-token-control` to run two further CPU arms. Each reads the support codes'
first token IDs, allows only those IDs for the first greedy token, then decodes freely.
The rule is identical for the base model with the table and the adapter with the table
removed. The receipt records the unrestricted top token, highest-scoring allowed token
and logit gap. It verifies full-token parity whenever the original first token was allowed.
The development comparison was fixed before collecting these arms. It uses seeds 1107 and 1108,
two tables per seed, 20 examples and four queries per group, batch size 8.

In the Doppler runner, `B1_WITH_FIRST_TOKEN_CONTROL=1` adds `ra_first_bare` and
`kv_first_ctx` on development tables. Enable `B1_WITH_READOUT_ADAPTER=1`,
`B1_WITH_CONTROLS=1` and `B1_WITH_KV_SNAPSHOT=1` alongside it. Compare each extra
arm with `ra_bare` or `kv_ctx` on the same questions. A GPU run still needs the
normal resource check. CPU evidence for the decoder rule is in [RESULTS.md](RESULTS.doc.jsonl).

### MiniCPM4 0.5B transfer

The [locked comparison](minicpm4_confirmation_lock.json) uses the redesigned readout adapter and unmodified greedy decoding on the catalog's F16 MiniCPM4 checkpoint. The 37-group confirmation design contains 96 tables for this run. Each question asks about a noun absent from its own table. Every table contributes equally to the reported difference.

Start with the two development tables in the lock. Enable `B1_WITH_CONTROLS=1`, `B1_WITH_KV_SNAPSHOT=1`, and `B1_WITH_READOUT_ADAPTER=1`. Use the lock's `method.skip_arms`, engine revision and artifact. Run `python3 minicpm4_compare.py compatibility smoke.json --out smoke-summary.json` to check every fresh and restored token and the balanced guessing control before using the confirmation split.

For confirmation, set `B1_ALLOW_CONFIRM` to the SHA-256 of the lock. Generate the same 96-table design for every invocation and set `B1_TABLE_RANGE=start:end` to select consecutive ranges of four. The half-open range controls memory use and preserves the original question identifiers. Run `python3 minicpm4_compare.py confirm RANGE_RECEIPTS... --out summary.json` to check completeness, compare each arm, and report the setup and serving costs. `readout_adapter_compile_ms` charges the adapter for shared preparation and capture as well as its own fit and upload. Word codes and multi-part codes are reported separately.

### Query counts that recover setup time

After the locked study writes `DONE`, run `python3 minicpm4_cost_report.py STUDY_DIRECTORY OUTPUT_DIRECTORY`. The `--wait` option leaves the reporter idle until that marker appears. It verifies the final summary and every range against the study's digest ledger before reading paired timings.

`confirmation/TABLE_COSTS.md` and `confirmation/costs.json` give the positive integer query counts at which each method is at least as fast as its counterpart. Each comparison uses full setup plus the observed mean answer time, including feature acquisition for the classifier and cache restore for warm KV. The report retains all 96 tables. It separates word codes, two-part codes and tokenizer lengths, and flags the four tables whose run spanned the reported build. The secondary outside-range cohort covers the other 92. The command `python3 table_costs.py RECEIPTS...` remains available for already completed development receipts.
