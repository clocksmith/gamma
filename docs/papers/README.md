# Frozen manuscript snapshots

These are byte-for-byte copies of the December 11, 2026 reader editions. They are not arXiv submission receipts. Gamma's repository software license does not change the rights in the manuscripts or bundled data.

| Paper | Artifacts | Source revision and status |
| --- | --- | --- |
| Proving a Shared Dictionary Is Too Small | [17-page PDF](bits-sixbit-capacity-and-certificates/main.pdf) · [TeX source bundle](bits-sixbit-capacity-and-certificates/arxiv-submission.tar.gz) | Reader revision `5130ea40`; locally rebuilt. |
| How Much of a Self-Modifying Optimizer's Gain Is Continued Training? | [13-page PDF](self-transform-matched-state/main.pdf) · [TeX source bundle](self-transform-matched-state/arxiv-submission.tar.gz) · [Author handoff](self-transform-matched-state/README.md) | Reader revision `f5d175d14db4f4921ccc4fa612c0850bf291b4c6`; independent preprint review pinned to this bundle. |

Verify the PDFs and archives from this directory with `shasum -a 256 -c SHA256SUMS`.

Keep at most one source archive and one matching preview per paper. Replace both in place with the next verified edition and update the checksums and handoff together. Use pinned commits for older editions.
