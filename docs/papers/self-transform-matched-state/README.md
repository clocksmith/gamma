# Self-Transform v1: author handoff

**Status:** independently preprint-ready for author preview; not submitted. This is the first submission candidate. The review is pinned to source `f5d175d14db4f4921ccc4fa612c0850bf291b4c6` and the two hashes below. The files are identical to the Gamma freeze at `3239791b2`.

- [Upload archive](arxiv-submission.tar.gz): 65 files, 4,793,570 bytes. SHA-256: `58c41ece94eeaa8f0fadf80acfc9a80e2761060c1d615d96ddde27642012803a`.
- [Expected PDF](main.pdf): 13 pages, two figures, six tables. SHA-256: `c486d545c82bda33562818201fcc76d2d98f21d373cdefc01a91dbc979e6838c`. The opening checkpoint forks and exact update replay are part of this edition.

## Author preview

Title: *How Much of a Self-Modifying Optimizer's Gain Is Continued Training?*
Author: Anthony Robledo. Primary: `cs.LG`; optional cross-list: `cs.AI`. Use the title and abstract from the reviewed manuscript. Sign in, confirm category eligibility or endorsement, choose the license, and upload the archive. Check arXiv's own compiled preview for figure placement, table widths, page breaks and resolved citations. The author decides whether to submit. [arXiv preview guide](https://info.arxiv.org/help/submit/index.html#verify-and-correct-your-submission).

## Claim boundary

On handwriting, the gain over stopping was 25.97%. Against matched continued training, the first test's incremental effect was +0.35% with reset history and −1.19% with retained history. The retained deficit did not replicate on fresh seeds. Tuned Adam beat the retained evolving arm in 48/48 pairs. The frozen-proposer result remains nominal.

The separate Chandra/Baydin transfer study is not in this archive and earned no promotion. Chandra's separately computed medians were +6.01% for evolving versus the initial rate, +6.62% for freezing the learned rate versus the initial rate, and −0.55% for evolving versus freezing. The paired contrasts use a common denominator but their medians need not add.

**Freeze rule:** Keep at most one upload archive and its matching preview PDF per paper in Gamma's current tree. Replace them in place only with the next verified edition, updating the shared checksums and handoff in the same change. Earlier editions remain available through their pinned commits, not as extra copies in the slot.
