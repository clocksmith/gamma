"""Exercise the auditor on a temporary fixture made from previous published receipts.

Those historical outputs are used solely to test the accounting and vetoes.
No model result or performance number is written by this file.
"""
from pathlib import Path
import json,tempfile
from unittest.mock import patch
import audit_phase as a


def reject(fn):
    try:fn()
    except ValueError:return
    raise ValueError('missed veto')


def exercise(tmp):
    rows=a.read(a.HERE/'local-roots.json')
    docs=a.landmarks()
    def move(g,k,j):
        return dict(owner=g,source=k,target=j,digest=docs[g][j],ns=1)
    q=[0]+[1,3,7,6,4,5,2,7,1,0]*10
    cycle=dict(entry=move('embedded',-1,0),changes=[move('embedded',k,j) for k,j in zip(q,q[1:])])
    assert a.timings(cycle,docs)['peels']==10
    bad=dict(cycle,changes=cycle['changes'][:])
    bad['changes'][3]=move('embedded',7,2)
    reject(lambda:a.timings(bad,docs))
    reg={}
    for k in a.STORE:
        receipt=docs[k][-1]
        s=dict(lanes=16,threads=6,initial=receipt,final=receipt,proof_ns=1,registration_ns=2,storage=rows[k]['bytes'])
        reg[k]=dict(exit=move(k,1 if k=='side' else 4,-1),registration=s)
    reg['embedded']['idle']=move('embedded',4,0)
    baseline=a.read(a.LEGACY/'base.json')
    facts=baseline['facts']
    stamp=dict(full=a.ROOT)
    source=dict(scope=dict(stamp,other_count=819,projection_bytes=42467328),base=facts,parity=baseline['parity'])
    output={}
    docs0=dict(opening=source,cycle=cycle)
    grades={}
    history=[]
    transitions=[None]*4+[move('embedded',i,j) for i,j in [(0,1),(1,3),(3,7),(7,6),(6,4),(0,6),(6,2),(2,4)]]
    transitions.extend([move('controls',-1,1),move('controls',1,2),move('controls',2,4),move('side',-1,1),None])
    for tag,state,entry in zip(a.WALK,a.EXPECTED,transitions,strict=True):
        name=a.PREVIOUS.get(tag,tag) if tag in a.LABELS else 'base'
        old=a.read(a.LEGACY/(name+'.json'))
        v=dict(name=tag,state=state,move=entry,probe=dict(calls=7,steps=1),on_ns=1,off_ns=1,facts=old['facts'])
        history.append(v)
        if tag not in a.LABELS:continue
        w=old['work']
        projection=dict(steps=1+len(w['elapsed']),calls=7*(1+len(w['elapsed'])),nodes=w['nodes']+w['emitted']-8,
                        seconds=0.)
        docs0[tag]=dict(v,projection=projection,generation_ns=1+int(w['seconds']*1e9),work=w)
        output[tag]=w['output_ids']
        g=a.read(a.LEGACY/(name+'-scored.json'))
        grades[tag]={k:dict(n=r['n'],sha=r['sha'],ended=r['end'],parsed=r['raw']['parse'],hits=r['raw']['hits'],
              native=r['success'],semantic_hits=r['converted']['hits'],converted=r['semantic']) for k,r in g.items()}
    docs0.update(probes=dict(registry=reg,history=history,lora_bytes=64512,lora_decode_ns=1),
                closing=dict(output=output,final=facts,stamp=stamp,elapsed_ns=1,peak_kib=1),grades=grades)
    tests=['opening',*a.LABELS[:3],'cycle',*a.LABELS[3:],'probes','closing']
    for k,v in docs0.items():(tmp/(k+'.json')).write_text(json.dumps(v))
    path=tmp/'phase-events.jsonl'
    path.write_text(''.join(json.dumps(dict(event='written',name=k,digest=a.pin(docs0[k])))+'\n' for k in tests))
    with patch.object(a,'RUN',tmp),patch.object(a,'HERE',tmp):
        for f in ('local-roots.json','controls.json'):(tmp/f).symlink_to(Path(__file__).resolve().parent/f)
        (tmp.parent/'integer_complex').symlink_to(Path(__file__).resolve().parent.parent/'integer_complex')
        assert a.audit()['identical']
        (tmp/'cycle.json').write_text(json.dumps(bad))
        reject(a.audit)
    history[7]['facts']=dict(facts,raw_sha='0'*64,sha=a.pin(['0'*64]))
    reject(lambda:a.events(history,reg,docs))


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as td:
        p=Path(td)/'replay'
        p.mkdir()
        exercise(p)
    print('Historical fixture and three vetoes passed.')
