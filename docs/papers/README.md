# Frozen manuscript snapshots

These are byte-for-byte copies of the December 11, 2026 reader editions. They are not arXiv submission receipts. Gamma's repository software license does not change the rights in the manuscripts or bundled data.

| Paper | Artifacts | Source revision and status |
| --- | --- | --- |
| Proving a Shared Dictionary Is Too Small | [17-page PDF](bits-sixbit-capacity-and-certificates/main.pdf) · [TeX source bundle](bits-sixbit-capacity-and-certificates/arxiv-submission.tar.gz) | Reader-language and accessible-figure revision on independently reviewed source `079ebe76b13395caffac01b595cdc2ebb40ccf80`; verified clean rebuild. |
| How Much of a Self-Modifying Optimizer's Gain Is Continued Training? | [13-page PDF](self-transform-matched-state/main.pdf) · [TeX source bundle](self-transform-matched-state/arxiv-submission.tar.gz) · [Author handoff](self-transform-matched-state/README.md) | Reader revision `3afa5ebb5b496b2eac9010c0745fcb1733b23238`; independent preprint review pinned to this bundle. |

Verify the PDFs and archives from this directory with `shasum -a 256 -c SHA256SUMS`.

Keep at most one source archive and one matching preview per paper. Replace both in place with the next verified edition and update the checksums and handoff together. Use pinned commits for older editions.
