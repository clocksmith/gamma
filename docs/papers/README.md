# Frozen manuscript snapshots

These are verified author release snapshots, not arXiv submission receipts. Gamma's repository software license does not change the rights in the manuscripts or bundled data.

| Paper | Artifacts | Source revision and status |
| --- | --- | --- |
| Proving a Shared Dictionary Is Too Small | [10-page PDF](bits-sixbit-capacity-and-certificates/main.pdf) · [TeX source bundle](bits-sixbit-capacity-and-certificates/arxiv-submission.tar.gz) | December 12 author preview with the six-ID `LinearFilter` example. The archive includes the unchanged 15-page supplement. A clean build matched the [public PDF](https://256.one/works/papers/proving_a_shared_dictionary_is_too_small.pdf) byte for byte. The six-file proof and 704-file minimum both passed replay. |
| How Much of a Self-Modifying Optimizer's Gain Is Continued Training? | [13-page PDF](self-transform-matched-state/main.pdf) · [TeX source bundle](self-transform-matched-state/arxiv-submission.tar.gz) · [Author handoff](self-transform-matched-state/README.md) | December 12 reader revision based on source `395ff497ce763ad333d0dc071d8a58cfb2c37677`; exact rebuild and archived verification passed. |

Verify the PDFs and archives from this directory with `shasum -a 256 -c SHA256SUMS`.

Keep at most one source archive and one matching preview per paper. Replace both in place with the next verified edition and update the checksums and handoff together. Use pinned commits for older editions.
