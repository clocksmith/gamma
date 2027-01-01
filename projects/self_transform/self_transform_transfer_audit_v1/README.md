# Transfer audit v1 (development)

**Status:** development. Nothing sealed. Route A steps 1 to 3 of the owner's 2026-12-06 plan: can a
cheap same-parent audit predict, before the next research cycle, whether a proposer change will
transfer, needs its carried state, or does nothing? Route B (another self-modifying proposer) stays
closed under the [v4_dev reopen condition](../self_transform_neural_proposer_v4_dev/README.md). The
Self-Transform paper remains a negative result.

| Part | What it is |
| --- | --- |
| [exploratory/crossed-probe-2026-12-06](exploratory/crossed-probe-2026-12-06/RECORD.doc.jsonl) | Step 1. The unarchived 10/12 vs 7/12 probe, recorded with its provenance, and a pinned, replayed reconstruction. The reported pattern does not reproduce. |
| [benchmark/](benchmark/build_benchmark.py) | Step 2. Retrospective benchmark: 126 decision items from 16 archived lineage groups. Whole groups (study × family) are held out; the audit view exposes only records known at each decision point. |
| [PROTOCOL-DRAFT.md](PROTOCOL-DRAFT.doc.jsonl) | Proposed transfer metric, equal-cost baselines, win criteria and reserved confirmation seeds. Waits for owner decisions before anything is sealed. |
| [lab/](lab/RECORD.doc.jsonl) | Step 3, development only. Audit, five equal-budget baselines and planted controls on fresh secant lineages; transfer, attribution and refusal scored separately with lineage-paired uncertainty. The audit did not qualify: below reset-only on planted transfers (-0.110 BA, CI [-0.272, -0.042]). Not sealed. |

## Commands (from the Gamma root)

```bash
python3 projects/self_transform/self_transform_transfer_audit_v1/benchmark/build_benchmark.py .
(cd projects/self_transform/self_transform_transfer_audit_v1/benchmark && python3 -m unittest test_benchmark)
node projects/self_transform/self_transform_transfer_audit_v1/exploratory/crossed-probe-2026-12-06/probe.mjs <new-receipt-path>
```

The benchmark build reads only pinned receipts in `.work/` (their SHA-256 digests are in
`benchmark/retrospective-v1.manifest.json`) and is deterministic; the tests rebuild it and compare hashes.

## Benchmark rules

- **Holdout unit:** a lineage group is one study and one family, with every seed, generation and stage.
  All `self_transform_secant_regen_v1` groups are held out; the other 14 groups are development. The
  split was fixed before any outcome was computed. It is not designer-blind: the secant results were
  already known.
- **Decision-time view:** `visible_records(group, item)` returns earlier stages in full and only
  generations below `generationsVisible` of the item's stage. Same-parent paired checks appear once
  their stage is complete. Outcomes are stored apart from evidence.
- **Outcomes:** `withinCycle` is the evolving-vs-fixed advantage at the stage's last generation on the
  same seeds; `nextCycle` is the same candidate on the next stage's fresh seeds (chain or same-parent).
- **Checks** (`test_benchmark.py`, 7 tests): pinned sources; replays (`v4-02/03`, `v5-02`, `v6-02`)
  equal their originals in every measured field and are not double-counted; whole-group split; no
  leakage (mutation-checked against a one-generation and a later-stage leak); reserved confirmation
  seeds disjoint from every archived, probe and derived seed; labels equal to the secant studies'
  own analyses.
- **Excluded:** `self-transform-01/02` and `v2-01/02` (one seed each); the neural-proposer studies
  (Python receipts with a different shape; to be added if step 3 needs them).

## Finding that shapes step 3

Development groups contain no positive outcomes (44 none and 8 harm within cycle; 3 none and 3 harm
next cycle). A "never transfers" predictor is nearly perfect there, so the audit cannot be developed
or judged on archived lineages alone. Step 3 needs positive-control lineages with known classes; see
[PROTOCOL-DRAFT.md](PROTOCOL-DRAFT.doc.jsonl#what-the-retrospective-benchmark-shows).
