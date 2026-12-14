#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=../fold OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 MKL_NUM_THREADS=1
shasum -a 256 -c RECEIPT.sha256
shasum -a 256 -c PLAN.sha256
bash lock.sh |cmp - LOCK.sha256
python3 -B test_rank.py ../bithead
python3 -B - <<'PY'
from pathlib import Path
import subprocess,json,tempfile
with tempfile.TemporaryDirectory() as td:
    new=Path(td)/'inverse.u16'
    out=subprocess.check_output(['python3','-B','upper.py','../bithead/runs',str(new)])
    assert out==Path('upper.json').read_bytes()
    assert new.read_bytes()==Path('inverse.u16').read_bytes()
expected=json.loads(Path('recomputed.json').read_text())
original=json.loads(Path('lower.json').read_text())
assert expected.pop('all_original_scores')==original['scores_digest']
seen=json.loads(subprocess.check_output(['python3','-B','check_rank.py','../bithead','.']))
assert seen==expected
print(seen)
PY
if test -n "${MODEL:-}" && test "${WITH_CHECKPOINT:-0}" = 1; then
    python3 -B lower.py ../bithead/runs|cmp - lower.json
    python3 -B check_rank.py ../bithead . --checkpoint|cmp - recomputed.json
fi
