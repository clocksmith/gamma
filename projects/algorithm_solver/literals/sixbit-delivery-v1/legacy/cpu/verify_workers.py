import os
from pathlib import Path
OUTPUT = Path(os.environ.get('SIXBIT_OUTPUT', '.')).resolve()
OUTPUT.mkdir(exist_ok=True, parents=True)
LITERALS = Path(__file__).resolve().parents[3]
import concurrent.futures as cf
import hashlib
import json
import os
from pathlib import Path
import statistics
import sys
import time

root = LITERALS / 'capacity-ladder-v1'
sys.path[:0] = [str(root), str(root.parent / 'capacity-boundary-v1')]
import real_corpora, check_certificate

def check(row):
    key, programs, proof = row
    return key, check_certificate.check(programs, proof)

if __name__ == '__main__':
    corpora = real_corpora.corpora()
    jobs = [(key, progs, json.loads(path.read_bytes())) for key, progs in sorted(corpora.items())
            if (path := root / 'certificates' / (key.replace('/', '-') + '.json')).exists()]
    want = [(k, proof['refutes']+1) for k, _, proof in jobs]
    results = {'pinned_cpu_verification': {'certified': want, 'node_counts': [[k,len(p['nodes'])] for k,_,p in jobs], 'cpu_count':os.cpu_count()},'seconds':{}}
    for rounds in range(3):
        for workers in ([1,2,4] if rounds % 2 == 0 else [4,2,1]):
            t = time.perf_counter()
            if workers==1: actual = list(map(check,jobs))
            else:
                with cf.ProcessPoolExecutor(max_workers=workers) as p:
                    actual = list(p.map(check,jobs))
            sec = time.perf_counter()-t
            assert actual==want, (actual,want)
            results['seconds'].setdefault(workers,[]).append(sec)
            print(rounds,workers,round(sec,3),flush=True)
    results['median_seconds']={k:statistics.median(v) for k,v in results['seconds'].items()}
    print(json.dumps(results,indent=2))
    (OUTPUT/'result.json').write_text(json.dumps(results,indent=2)+'\n')
