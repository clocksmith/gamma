#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
shasum -a 256 -c RECEIPT.sha256 >/dev/null
bash lock.sh | cmp - LOCK.sha256
export PYTHONPATH=../gqa_cpu:../response:../siblings:../packed_cpu:../lifts
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
sed 's/"bits": 512/"bits": 0/' amd-check.json | cmp - mac-check.json
python3 -B judge_race.py amd.json ../residues/observed.jsonl | cmp - verdict.json
python3 -B report_speed.py | cmp - TABLES.md
if [[ "${WITH_TENSORS:-0}" = 1 ]]; then
    export STUDY=$(cd ../.. && pwd)
    python3 -B - <<'PY'
from pathlib import Path
from tempfile import TemporaryDirectory
import sys,os,subprocess
p=Path.cwd()
with TemporaryDirectory() as d:
    subprocess.run(['bash',p/'stage.sh'],cwd=d,check=True,stdout=subprocess.DEVNULL)
    binary=str(Path(d)/'test.so')
    args=['cc','-O3','-std=c11','-Wall','-Wextra','-Werror','-fPIC','-shared','covered.c','gqa_pair.c','residue.c','-o',binary]
    if sys.platform!='darwin':args+=['-lcrypto']
    subprocess.run(args,cwd=d,check=True)
    data=subprocess.check_output([sys.executable,'-B','check_fine.py'],cwd=d,env=dict(os.environ,SMALL=binary,PYTHONPATH=d))
    assert data.replace(b'"bits": 512',b'"bits": 0')==(p/'mac-check.json').read_bytes()
PY
fi
echo 'Checked the synthetic CPU comparison, 260 registered moves, all benchmark conditions and original hashes.'
