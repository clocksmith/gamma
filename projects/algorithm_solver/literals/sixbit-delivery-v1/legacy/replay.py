"""Re-run the historical byte archives, exact subset control, and CPU checker."""
import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
RECIPES = {'subset':'pilot.py', 'wgsl':'smoke.py', 'cpu':'verify_workers.py'}

def verify_inputs(folder):
    locks=json.loads((HERE/'input-lock.json').read_bytes())[folder]
    for name,digest in locks.items():
        actual=hashlib.sha256((HERE.parents[1]/name).read_bytes()).hexdigest()
        if actual!=digest:
            raise ValueError(f'pinned input differed: {name}')


def reveal(folder):
    verify_inputs(folder)
    old = json.loads((HERE/folder/'historical.json').read_bytes())
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        run = subprocess.run([sys.executable,'-B',str(HERE/folder/RECIPES[folder])],cwd=tmp,
                             env={**os.environ,'SIXBIT_OUTPUT':str(tmp),'PYTHONDONTWRITEBYTECODE':'1'},check=True,
                             stdout=subprocess.PIPE,text=True)
        cur = json.loads((tmp/'result.json').read_bytes())
        if folder == 'wgsl':
            assert cur == old
            hashes = {}
            for line in (HERE/folder/'archive-sha256.txt').read_text().splitlines():
                digest,name = line.split()
                assert hashlib.sha256((tmp/name).read_bytes()).hexdigest() == digest
                hashes[name] = digest
            return {'historical_match':True,'archives':hashes,'independent_decodes':8,'result':cur}
        if folder == 'subset':
            pins = json.loads((HERE/folder/'frozen.json').read_bytes())
            current_pins = json.loads((tmp/'frozen.json').read_bytes())
            assert {k:v for k,v in pins.items() if k!='scipy'} == {k:v for k,v in current_pins.items() if k!='scipy'}
            def decisions(data):
                return [{k:v for k,v in row.items() if k!='solver_seconds'} for row in data['results']]
            assert cur['toy']==old['toy'] and decisions(cur)==decisions(old)
            rows=cur['results']
            return {'historical_match':True,'scipy':current_pins['scipy'],'batches':len(rows),
                    'branch_and_bound_reported_optimal':sum(row['status']==0 for row in rows),
                    'active_reductions':sum(row['tie_labels']<row['fixed_labels'] for row in rows),
                    'byte_reductions':sum(row['tie_bytes']<row['fixed_bytes'] for row in rows),
                    'newly_at_or_below_64':sum(row['fixed_labels']>64>=row['tie_labels'] for row in rows),
                    'sum_fixed_minus_tie_bytes':sum(row['fixed_bytes']-row['tie_bytes'] for row in rows)}
        assert cur['pinned_cpu_verification']['certified']==old['pinned_cpu_verification']['certified']
        assert cur['pinned_cpu_verification']['node_counts']==old['pinned_cpu_verification']['node_counts']
        return {'historical_answer_match':True,'confirmation_runs_per_worker_count':3,'result':cur}

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('demo',choices=RECIPES);p.add_argument('--out',type=Path); a=p.parse_args()
    data=json.dumps(reveal(a.demo),indent=2)+'\n'
    if a.out:a.out.write_text(data)
    else:print(data,end='')
