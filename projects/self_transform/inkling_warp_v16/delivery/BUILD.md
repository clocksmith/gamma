# Rebuild a transfer

**A receiver needs verified task files and an existing compatible checkpoint.** It gets no source state vectors or KV images. Its own worker performs the entire read. The output changes are confined to the selected private job.

The source is the original [shared-history worker](../branch/PLAN.md), with `$SOURCE` pointing to its practice build and `$RUN` to its private verified AMD run. The names below are fresh paths.

```sh
shasum -a 256 -c delivery/MOVE.sha256
python3 -B delivery/build.py "$SOURCE" "$RUN" "$NEW"
cmp "$NEW/transfer.sha256" delivery/smoke.sha256
node delivery/test.mjs "$NEW" "$RUN" "$EMPTY"
```

The offline test reads the original observations, exercises the receiving scheduler, verifies exact agreement for each decision and rejects a mismatched context, wrong job, missing approval or changed bytes. This test supplies the original scores. Only the subsequent physical trial can check numerics on a different peer. The installed program has no access to these offline files.

The same AMD study guard and separate Jetson launcher from [the first practice transfer](../branch/ORIN.md) reserve the device. Sequence 0 is two practice jobs. The full 20-job test uses sequence 1 with a separate frozen manifest. The launcher must verify the closure and approval payload before startup. Use a fresh trial directory. Never let a copied file supply its own list of trusted digests.
