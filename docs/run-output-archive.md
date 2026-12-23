# Run output archive

Raw output from finished runs lives on the mesh SSD, not in Git. Summaries, scripts, small results and every file that code names stay here.

On December 23, 2026, 2,322 raw files (8.0 GB) left `projects/enwiki9/results`, `projects/distillation/translation/runs` and
`projects/embeddinggemma_subsets`. A run folder that any script, test, workflow or data file names was kept whole.

Get files back with their original paths:

```sh
git archive --remote=orin:/mnt/storage/deco-archive/git-mirrors/gamma.git before-cleanup-20261223 <path> | tar -x
```

List what was there: `git ls-tree -r --name-only c0ae8e63f <path>`. GitHub also keeps every file at commit `c0ae8e63f`.

The mirror holds the whole repository. It passed `git fsck --full`, and 40 random files were restored and matched.
An older set of 25 files has [its own catalog](../projects/enwiki9/docs/archive-maintenance/README.md).
