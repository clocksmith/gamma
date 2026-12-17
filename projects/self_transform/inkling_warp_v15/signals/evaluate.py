"""Only score a previously pinned set of files, after checking GPU parity and JS replay."""
from pathlib import Path
import json
import subprocess
import sys
import numpy as np
import tempfile
from hashlib import sha256

from learn import (CHECKS, NAMES, features, predict, normalized, margins, MODEL, TRAINING, STAMP)
from prepare_worker import HERE, REF
from verify_run import check
from adjudicate import score


def apply(files,states,gaps):
    selected=json.loads((files/'selection.json').read_bytes())
    job=dict(identity=dict(model=MODEL,role=STAMP.hex(),source=TRAINING.hex()),
             margins=gaps.tolist(),checks={})
    for name in (*NAMES,'adaptive','ordinary','first'):
        kinds=[]
        ids=[]
        scores=[]
        for j,k in enumerate(CHECKS):
            kind=name if name in NAMES else selected[k][name]
            spec=selected[k]['candidates'][kind]
            packet=(files/kind/(k+'.sgr')).read_bytes()
            assert sha256(packet).hexdigest()==spec['sha256'] and len(packet)==spec['bytes']
            result=predict(packet,j,kind,*features(states,gaps,j,kind))
            kinds.append(kind)
            ids.append(spec['sha256'])
            scores.append(result)
        job['checks'][name]=dict(variants=kinds,ids=ids,outputs=np.stack(scores,axis=1).tolist(),
           bytes=sum(selected[k]['candidates'][t]['bytes'] for k,t in zip(CHECKS,kinds)))
    return job


def validate(files,raw,job):
    with tempfile.TemporaryDirectory() as td:
        case=Path(td)/'request.json'
        case.write_text(json.dumps(job,allow_nan=False))
        buf=Path(td)/'observed.f32'
        buf.write_bytes(raw)
        x=json.loads(subprocess.check_output(['node',str(HERE/'verify_files.mjs'),str(files),str(buf),str(case)]))
    assert x['transitions']==len(job['margins'])*32 and x['tests']==len(job['checks'])*4*len(job['margins'])
    return x


def grade(gpu,files,out):
    records,raw,device=check(gpu,'review')
    job=apply(files,normalized(raw),margins(records))
    audit=validate(files,raw,job)
    results=job['checks']
    items=json.loads((REF/'requests.json').read_bytes())
    controls=json.loads((REF/'receipts/files/all.json').read_bytes())
    # Numerical predictions must be final before opening the public labels.
    for name,data in results.items():
        data['answers']={e['id']:''.join(str(int(x>0)) for x in r)
                         for e,r in zip(items,data['outputs'],strict=True)}
    fixed=controls['fixed']
    assert results['keep']['answers']==fixed and len(items)==64
    truth=json.loads((REF/'judge.json').read_bytes())
    assert truth==json.loads((REF/'author.json').read_bytes())
    def tally(pred):
        info=score(items,truth,pred)
        info.update(false_approval=[k for k in pred if pred[k][0]=='1' and truth[k][0]=='0'],
                    missed_disclosure=[k for k in pred if pred[k][2]=='0' and truth[k][2]=='1'],
                    gained=[k for k in pred if pred[k]==truth[k]!=fixed[k]],
                    lost=[k for k in pred if fixed[k]==truth[k]!=pred[k]])
        return info
    moves={name:tally(r['answers']) for name,r in results.items()}
    usual={k:tally(v) for k,v in controls.items()}
    for k in ['odds','terminal','ordinary','early_terminal','concat']:usual['new_'+k]=moves[k]
    best=max(v['case_exact'] for v in usual.values())
    leaders=[v for v in usual.values() if v['case_exact']==best]
    candidate=moves['adaptive']
    compare=leaders+[usual['fixed']]
    gate=(candidate['case_exact']>=best+7
          and all(candidate['per_check_correct'][k]>=max(v['per_check_correct'][k] for v in compare)
                  for k in ['supported','disclosed'])
          and all(len(candidate[k])<=min(len(v[k]) for v in compare)
                  for k in ['false_approval','missed_disclosure']))
    report=dict(advance=gate,best=best,ordinary=usual,results=moves,device=device,
                check_count=audit['tests'],transitions=audit['transitions'],worst=audit['worst'],
                kinds={k:v['variants'] for k,v in results.items()},bytes={k:v['bytes'] for k,v in results.items()})
    out.mkdir(exist_ok=False)
    for k,v in [('proposals',job),('grade',report),('runtime',audit)]:
        (out/(k+'.json')).write_text(json.dumps(v,indent=2,sort_keys=True,allow_nan=False)+'\n')
    for k,info in moves.items():
        print(k,info['case_exact'],info['group_exact'],list(info['per_check_correct'].values()),
              len(info['false_approval']),len(info['missed_disclosure']),results[k]['bytes'])
    print('advance',gate,'adaptive',results['adaptive']['variants'])


if __name__=='__main__':
    if not __debug__:raise SystemExit('Checks required')
    grade(*map(Path,sys.argv[1:]))
