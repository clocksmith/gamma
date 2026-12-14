"""Evidence audit for the fixed directory, with no runtime imports."""
from pathlib import Path
import math,hashlib,itertools,json,sys

def read(p):return json.loads(Path(p).read_bytes())
def need(v):
    if not v:raise ValueError('directory audit')

def audit():
    nominal=read('test.json')
    need(nominal['scalar']==3*32306 and len(nominal['refusals'])==20)
    stress=nominal['state']
    need(stress['checks']==5815080 and stress['guarded']>0 and all(
        x[2:]==[96,0,0] for x in stress['directory']['counts'].values()))
    before=read('../carry/verdict.json')
    other=read('../carry/controls.json')
    first=[json.loads(s) for s in Path('../carry/matrices.jsonl').read_text().splitlines()]
    records=[json.loads(s) for s in Path('matrices.jsonl').read_text().splitlines()]
    orders=sorted(''.join(s) for j in (1,2,3) for s in itertools.permutations('ABC',j))
    visit=[letter for state in orders for letter in (state,'')]+list('ABC')+[
        it for p in itertools.permutations('ABC') for it in (''.join(p),''.join(p[1:]))]+['']
    need([s['menu'] for s in records]==['learned','mixed','heavy','Q'])
    root=before['sha']
    summary={}
    for j,x in enumerate(records):
        name=x['menu']
        q=name=='Q'
        rep=x['report']
        packed=bytes.fromhex(rep['packed'])
        data=bytes([int(q)])+bytes.fromhex(root)+b''.join(bytes.fromhex(h) for h in x['packets'])+packed
        need(rep['binding']==hashlib.sha256(b'Directory 1\0'+data).hexdigest())
        need(x['root']==root and len(packed)==rep['bytes']==(0 if q else 72))
        need(rep['program_bytes']==(4092 if q else 12276))
        need(list(x['oracle'])==['11','17','23'])
        if not q:
            need(first[j]['packets']==x['packets'])
            need(packed.hex()==''.join(o['label'] for o in x['oracle'].values()))
            for site,rec in x['oracle'].items():
                labels=[v>>b&3 for v in bytes.fromhex(rec['label']) for b in (0,2,4,6)]
                n=rec['counts']
                need(n==rep['counts'][site] and len(labels)==96 and max(labels)<=2)
                need([labels.count(i) for i in range(3)]==n[2:])
                prior=first[j]['reports'][site]
                need(n[:2]==[prior['groups'],sum(prior['counts'][1:])])
        else:
            need(x['packets']==[hashlib.sha256(Path('../generation/functions-run/q2.bin').read_bytes()).hexdigest()])
        actual=x['path']
        names=['Q',''] if q else visit
        need(names==[v['name'] for v in actual])
        known={'':root}
        last=''
        for idx,r in enumerate(actual):
            target=r['name']
            need(known.setdefault(target,r['sha'])==r['sha'] and len(bytes.fromhex(r['sha']))==32)
            keep=0
            while keep<min(len(last),len(target)) and last[keep]==target[keep]:keep+=1
            steps=[1 if target else -1] if q else [64-ord(v) for v in last[keep:][::-1]]+[ord(v)-64 for v in target[keep:]]
            need(steps==r['ops'] and r['expanded']==rep['expansion']+4*len(steps)+(0 if q else 24))
            need(set(r['checks'])==set(x['oracle']))
            for k,(bad,n,changes) in r['checks'].items():
                need(not bad and n==2304*(3072 if q else 2048) and 0<=changes<=n)
                if idx<30:
                    result=x['oracle'][k]['outputs'][target or last]
                    need(changes==result[1] and len(bytes.fromhex(result[0]))==32)
            last=target
        error=math.fsum(rec['error']['squared'] for rec in x['oracle'].values())
        peak=max(rec['error']['max_abs'] for rec in x['oracle'].values())
        hit=dict(moves=len(actual),images=len(set(known.values())),error=error,max_abs=peak,menu=rep['program_bytes'],
                 directory=rep['bytes'],peak_parameters=max(a['expanded'] for a in actual))
        if not q:
            oracle=other['tests'][name]['sites']
            unit=math.fsum(w['band']['error'] for w in oracle.values())
            e=before['scores'][name]['energy']
            hit.update(counts=[sum(t[i] for t in rep['counts'].values()) for i in [4,3,2]],matches_oracle=math.isclose(error,unit,rel_tol=1e-10),
                ratio=math.sqrt(error/e),oracle=math.sqrt(unit/e),swapped=before['scores'][name]['results'][before['scores'][name]['best']]['relative'])
        summary[name]=hit
    return dict(root=root,commands=sum(s['moves'] for s in summary.values()),runs=summary,
                matches=all(s.get('matches_oracle',True) for s in summary.values()),
                deliberate_three_bit_failures=stress['guarded'])

if __name__=='__main__':print(json.dumps(audit(),sort_keys=True,indent=2))
