# Rebuild the placement control

**The device runs the original router over the whole expert set.** Only row addressing, residency and the timing of route recording change. Both runs hash the same complete bank. The route IDs are copied to a bounded 12 MiB verification buffer in submission order and checked for valid range after each input. No IDs are sent back to select device rows. The largest field requires a 679,477,248-byte storage binding. There is no fallback to a subset.

From the v16 directory, use the [pinned history worker](../branch/PLAN.md) as `$TREE`, the cache package before deployment. Both inputs are public development data. Use fresh output directories.

```sh
shasum -a 256 -c resident/FREEZE.sha256
node resident/test.mjs "$MODEL"
python3 -B resident/test_check.py
python3 -B resident/build.py "$TREE" "$BUILD/practice" smoke
python3 -B resident/build.py "$TREE" "$BUILD/full" cache
cmp resident/smoke.sha256 "$BUILD/practice/transfer.sha256"
cmp resident/cache.sha256 "$BUILD/full/transfer.sha256"
```

Use the same approved physical AMD launcher, source runtime, manifest and service guards as the paired history run. Run mode 0 first. Validate the stored transcripts and private original buffers, then mode 2 only if all practice answers, histories and routes agree. Public audit without the private checks follows.

```sh
python3 -B resident/verify_run.py receipts "$PRACTICE_RUN" --smoke
python3 -B resident/verify_run.py receipts "$FULL_RUN"
```

Supply `--original` on the executing machine or a private copy to independently check the sample, lesson and correction bytes. Supply the development key with `--truth` for the optional count. The checker also compares all full-run predictions with the original development receipt. Use the archived transcript rather than inferred kernel counts for transfer evidence. The inner query includes both decisions. Reimport is charged separately from a normal switch.
