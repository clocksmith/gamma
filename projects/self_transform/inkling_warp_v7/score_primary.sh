#!/bin/bash
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1
python3 report.py deadline.json d1.jsonl "$@" >summary.json
python3 diagnostics.py summary.json >decision-check.json
node replay_packets.mjs "$@"
python3 check_receipts.py "$@"
python3 - <<'PY'
import json
r=json.load(open('summary.json'))
for name,x in r['results'].items():
    print(name,{k:x.get(k) for k in ['fit','dev','pairs','retain','fixed','lost','max_margin_change']})
print('discordant',r['discordant_pairs'],'pass',r['passes'])
PY
