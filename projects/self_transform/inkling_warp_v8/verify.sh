#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1
shasum -a 256 -c RECEIPT.sha256
shasum -a 256 -c SCORER.sha256
for f in screen smoke study fused jvp; do
  grep -Ev '  (server/|node_modules/|chat-models.json|cpu.py|tail_probe.py|expert.c)' "$f.sha256" | shasum -a 256 -c -
done
scratch=$(mktemp -d)
trap 'rm -rf "$scratch"' EXIT
mkdir "$scratch/v8"
cp *.mjs *.inc *.sh *.py *.wgsl *.sha256 sin.bin raw1.jsonl "$scratch/v8"
ln -s "$PWD/../inkling_warp_v6" "$scratch/inkling_warp_v6"
ln -s "$PWD/../inkling_warp_v7" "$scratch/inkling_warp_v7"
(cd "$scratch/v8"; python3 tasks.py; bash build.sh; bash build.sh study; bash fused-build.sh)
for file in cases.json systems.json {smoke,study,fused}.{sh,mjs,sha256} bundle.wgsl bundled.mjs;do cmp "$file" "$scratch/v8/$file";done
for file in *.mjs;do node --check "$file";done
node test.mjs | cmp - cpu.json
python3 -m unittest test_score
python3 rules.py | cmp - rules.json
python3 screen.py | cmp - screen.json
python3 recount.py s3.jsonl smoke |cmp - smoke.json
python3 recount.py d1.jsonl |cmp - metrics.json
python3 devscore.py cases.json d1.jsonl |cmp - development.json
python3 replay-transaction.py d1.jsonl f1.jsonl |cmp - transaction.json
python3 tables.py |cmp - TABLES.md
python3 faults.py
python3 oracle.py |cmp - oracle.json
python3 support_geometry.py |cmp - coverage.json
python3 - <<'PY'
import json,math
rows=json.load(open('slopes.json'))
assert len(rows)==len(json.load(open('delta.json')))==16
for r in rows:
    assert all(math.isfinite(r[k]) for k in ['base','slope','finite_difference','positive_loss'])
    assert not r['positive_check']['flips'] and not r['base_check']['flips']
    assert r['route_changes'][:2]==[0,0]
    assert abs(r['slope']-r['finite_difference'])<0.0005
PY
