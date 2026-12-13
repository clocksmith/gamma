#!/bin/bash
# Run from this directory. All evaluation is offline.
set -euo pipefail
shasum -a 256 -c RECEIPT.sha256
shasum -a 256 -c FREEZE.sha256
shasum -a 256 -c INVERSE.sha256
python3 -B - <<'PYTHON'
from pathlib import Path
from hashlib import sha256
for spec in ['CPU.sha256','PROTECT.sha256','DIAG.sha256','launch-v1/DIAG.sha256','launch-v1/INVERSE.sha256']:
    for line in Path(spec).read_text().splitlines():
        digest,name=line.split('  ',1)
        if name.startswith('../reversible-runtime-specialization-20261211/'):
            continue  # LoRA files are required only for hardware replay.
        paths=[Path(spec).parent/name,Path(name),Path('../inkling_warp_v1')/name,
               Path('../inkling_warp_v1/first')/name,Path('../inkling_cpu_v1')/name]
        f=next(p for p in paths if p.is_file())
        assert sha256(f.read_bytes()).hexdigest()==digest, str(f)
PYTHON
python3 -B validate.py
node test.mjs
node --check inverse.mjs
node --check diagnose.mjs
node --check protect.mjs
python3 -B protection_score.py | cmp - protection-summary.json
python3 -B audit.py export | cmp - fresh/predictions.jsonl
python3 -B ../inkling_warp_v1/fresh/score.py fresh/cases.json fresh/predictions.jsonl | cmp - fresh/score.json
python3 -B paired.py | cmp - paired.json
for name in matched inverse diagnose; do
  python3 -B audit.py "$name" | cmp - "$name-summary.json"
done
python3 -B -m unittest -q test_audit
(cd ../inkling_warp_v1/fresh && python3 -B -m unittest -q test_score)
