# Six-Bit Rung 2 -> Rung 3 CPU Comparison (`capacity-hybrid-certificate-v1`)

**Status: O5 settled, Rung 2 gating rule frozen on seen dev data, code + verifier + exhaustive audit frozen in `SHA256SUMS-CODE`; FRESH PANEL NOT YET SELECTED OR SCORED.**

No external package has been downloaded and no fresh-panel family or ordinary directory has been selected or scored.

## Frozen Artifacts (Pre-Panel)

- [`PREREGISTRATION.md`](PREREGISTRATION.doc.jsonl) — protocol, leaf-soundness lemmas, hard proof caps (`5,000` nodes, `2,000,000` B canonical JSON, `30 s` 1-core verification), 2026-11-28 amendment (O5, ordinary-directory stratum, Rung 2->3 arms, canonical budget probes, predeclared win margins).
- [`O5_RESOLUTION.md`](O5_RESOLUTION.doc.jsonl) & [`probe_o5_highs.py`](probe_o5_highs.py) — empirical settlement of O5 (SciPy/HiGHS exports root LP duals for Lemma 2, zero checkable MIP proofs; strict two-interval separation).
- [`subspace_diagnostic.py`](subspace_diagnostic.py), [`gating_rule.py`](gating_rule.py), [`frozen_gating_rule.json`](frozen_gating_rule.json), [`DEV_GATING_FIT.md`](DEV_GATING_FIT.doc.jsonl) — cheap 2-ply distinct-next-defect-subspace rule trained strictly on the 59 seen corpora of `capacity-ladder-v1` (`A08` marked as worked example, not validation).
- [`baseline_common.py`](baseline_common.py), [`highs_arm.py`](highs_arm.py), [`hybrid.py`](hybrid.py), [`run.py`](run.py), [`score.py`](score.py), [`select_instances.py`](select_instances.py) — shared-baseline 3-arm runner, two-interval scorer, and dual-stratum seeded selector.
- [`verify_independent.py`](verify_independent.py) — zero-shared-code, stdlib-only verifier for `bits-defect-tree/v1`, `bits-hybrid-certificate/v1`, `bits-potential-certificate/v1`, and W2 dictionary replay.
- [`audit_hybrid.py`](audit_hybrid.py) & [`audit-hybrid-receipt.json`](audit-hybrid-receipt.json) — 11,038-corpus exhaustive soundness audit (`0` unsound bounds, `1,620` verified certificates, `274` brute-force `L0`/`L1` leaf checks, `10/11` positive-control catches).
- [`SHA256SUMS-CODE`](SHA256SUMS-CODE) — SHA-256 lock over all frozen code, rule, O5, and preregistration files before opening any fresh panel.
