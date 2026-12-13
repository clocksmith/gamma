# Self-Transform v1: author handoff

**Status:** December 12 reader revision for author preview; not submitted. Source revision `395ff497ce763ad333d0dc071d8a58cfb2c37677` in the isolated reader-fixes workspace. Verified by clean rebuild and replay. Independent editorial reviews on earlier versions do not apply to these exact bytes.

- [Upload archive](arxiv-submission.tar.gz): 4,798,120 bytes. SHA-256: `78f8558d1bd84349f9c1941a20084c4176f79da09db57f4dd16f046c4aea3f36`.
- [Expected PDF](main.pdf): 13 pages. SHA-256: `fe80653ee71975fa7b8032df1caf00badf7a024faa8dee43f13955f90378d6f9`. Figure 2 and Table 4 distinguish two fixed proposer snapshots.

## Author preview

Title: *How Much of a Self-Modifying Optimizer's Gain Is Continued Training?*
Author: Anthony Robledo. Primary: `cs.LG`; optional cross-list: `cs.AI`. Use the title and abstract from this manuscript. Sign in, confirm category eligibility or endorsement, choose the license, and upload the archive. Check arXiv's own compiled preview for figure placement, table widths, page breaks and resolved citations. The author decides whether to submit. [arXiv preview guide](https://info.arxiv.org/help/submit/index.html#verify-and-correct-your-submission).

## Claim boundary

On handwriting, the gain over stopping was 25.97%. Against matched continued training, the first test's incremental effect was +0.35% with reset history and −1.19% with retained history. The retained deficit did not replicate on fresh seeds. Tuned Adam beat the retained evolving arm in 48/48 pairs. The frozen-proposer result remains nominal.

The separate Chandra/Baydin transfer study is not in this archive and earned no promotion. Chandra's separately computed medians were +6.01% for evolving versus the initial rate, +6.62% for freezing the learned rate versus the initial rate, and −0.55% for evolving versus freezing. The paired contrasts use a common denominator but their medians need not add.

**Freeze rule:** Keep at most one upload archive and its matching preview PDF per paper in Gamma's current tree. Replace them in place only with the next verified edition, updating the shared checksums and handoff in the same change. Earlier editions remain available through their pinned commits, not as extra copies in the slot.
