# Reproduce selective storage

**A bad choice about what to keep can change the next decision.** The archived prediction used to forecast storage is never supplied to the learner. The input hash is identical to the [complete history run](../resident/PLAN.md). The guard and hardware closure are pinned. Build from that run's full worker in a private directory, with fresh destinations.

```sh
python3 -B surprise/forecast.py receipts/queues/cache.json receipts/queues/cache.zip
node surprise/test-when.mjs
python3 -B records.py open resident/direct-practice.zip "$PRACTICE"
python3 -B surprise/test-validate.py receipts "$PRACTICE"
python3 -B surprise/build.py "$DIRECT" "$TWO" smoke
python3 -B surprise/build.py "$DIRECT" "$TWENTY" cache
cmp "$TWO/transfer.sha256" surprise/smoke.sha256
cmp "$TWENTY/transfer.sha256" surprise/cache.sha256
```

The test of the checker uses practice data on which every feedback label is a first combination. It simulates the extra admission field in memory only and checks six broken records. The separate JavaScript test exercises repeated confirmations, missed combinations and resets. Both checks must pass before GPU work.

After a physical run, use the same record format as the earlier study. Include `--original` to verify all observation blocks, stored lesson bytes and correction digests before archival. The public recheck covers the remaining evidence. The two-job run uses `--smoke` instead of the development key.

```sh
python3 -B surprise/validate.py receipts "$TWO_RUN" --smoke --original --out "$TWO_RUN/audit.json"
python3 -B surprise/validate.py receipts "$RUN" --truth "$TRUTH" --original --out "$RUN/audit.json"
```
