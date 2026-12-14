# Frozen manuscript snapshots

These are verified author release snapshots, not arXiv submission receipts. Gamma's repository software license does not change the rights in the manuscripts or bundled data.

| Paper | Artifacts | Source revision and status |
| --- | --- | --- |
| Proving a Shared Dictionary Is Too Small | [12-page PDF](bits-sixbit-capacity-and-certificates/main.pdf) · [TeX source bundle](bits-sixbit-capacity-and-certificates/arxiv-submission.tar.gz) | December 13 formally verified v3 edition. Closes both six-file `three.js` minima exactly (72 under the 160-byte cap, 68 uncapped), replaces the Python checker with a pure Lean 4.36.0 raw-UTF-8 verifier (17 theorems, zero `sorry`, standard axioms only), and reports the equal-footing 40 GiB / 300 s verified benchmark on both git-frozen `V3_2_PROSPECTIVE` (48/48 vs. 44/48 core-guided RoundingSat+VeriPB, 24/48 default, 21/48 decision) and `V3_HOLDOUT` (72/72 vs. 67/72 core-guided RoundingSat+VeriPB, 0 OOMs, 0 contradictions). Matches the [public PDF](https://256.one/works/papers/proving_a_shared_dictionary_is_too_small.pdf) byte for byte. |
| How Much of a Self-Modifying Optimizer's Gain Is Continued Training? | [13-page PDF](self-transform-matched-state/main.pdf) · [TeX source bundle](self-transform-matched-state/arxiv-submission.tar.gz) · [Author handoff](self-transform-matched-state/README.md) | December 12 reader revision based on source `395ff497ce763ad333d0dc071d8a58cfb2c37677`; exact rebuild and archived verification passed. |

Verify the PDFs and archives from this directory with `shasum -a 256 -c SHA256SUMS`.

Keep at most one source archive and one matching preview per paper. Replace both in place with the next verified edition and update the checksums and handoff together. Use pinned commits for older editions.
