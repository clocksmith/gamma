# Self-Transform v1: author handoff

**Status:** independently preprint-ready for author preview; not submitted. This is the first submission candidate. The review is pinned to source `3afa5ebb5b496b2eac9010c0745fcb1733b23238` and the two hashes below. The independently reviewed update names the two fixed proposer snapshots on page one. The previous edition remains at `3239791b201eba40a626b5dd42051022c6efabee`.

- [Upload archive](arxiv-submission.tar.gz): 65 files, 4,793,581 bytes. SHA-256: `58ac25fc028a42153186b8ccd81813df703751c0429691360b15372fcc775043`.
- [Expected PDF](main.pdf): 13 pages, two figures, six tables. SHA-256: `fc278ad52ae17f8ad34dc5e1153f01e190a7ce2ab95bc3526d30aa0d3d1dbe16`. The opening checkpoint forks and exact update replay are part of this edition.

Independent delta-review SHA-256 `419f37a8a863c6a28580e9623de08e9a593c9af7ba5d652168adc9404cd7d31c`.

## Author preview

Title: *How Much of a Self-Modifying Optimizer's Gain Is Continued Training?*
Author: Anthony Robledo. Primary: `cs.LG`; optional cross-list: `cs.AI`. Use the title and abstract from the reviewed manuscript. Sign in, confirm category eligibility or endorsement, choose the license, and upload the archive. Check arXiv's own compiled preview for figure placement, table widths, page breaks and resolved citations. The author decides whether to submit. [arXiv preview guide](https://info.arxiv.org/help/submit/index.html#verify-and-correct-your-submission).

## Claim boundary

On handwriting, the gain over stopping was 25.97%. Against matched continued training, the first test's incremental effect was +0.35% with reset history and −1.19% with retained history. The retained deficit did not replicate on fresh seeds. Tuned Adam beat the retained evolving arm in 48/48 pairs. The frozen-proposer result remains nominal.

The separate Chandra/Baydin transfer study is not in this archive and earned no promotion. Chandra's separately computed medians were +6.01% for evolving versus the initial rate, +6.62% for freezing the learned rate versus the initial rate, and −0.55% for evolving versus freezing. The paired contrasts use a common denominator but their medians need not add.

**Freeze rule:** Keep at most one upload archive and its matching preview PDF per paper in Gamma's current tree. Replace them in place only with the next verified edition, updating the shared checksums and handoff in the same change. Earlier editions remain available through their pinned commits, not as extra copies in the slot.
