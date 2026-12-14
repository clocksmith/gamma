"""Weight geometry after real task training. Offline only. No training or inverse uses our matrices."""
from __future__ import annotations
import os,sys,json,math,hashlib,itertools
from pathlib import Path
import numpy as np
import matrix_rank as mr
from check_minor import check
from handoff import receive,need
import program12 as cl
from audit_trial import header,OFF,MODES,SPEC

SITES=(11,17,23)


def load(path):
    return json.loads(Path(path).read_bytes())


def verify(w,raw):
    return cl.sha(raw).hex()==w['packet']['sha'] and w['packet']['size']==len(raw)


def norm2(x):
    return sum(float(np.vdot(t,t)) for i in range(0,len(x),64)
                for t in [x[i:i+64].astype(np.float64)])


def ratio(x,y):
    return float(x/y) if y else None


def word_report(db,prior,edited):
    u=mr.image(prior,edited)
    n=mr.ORDER
    minor=u[:n,:n]
    proof=mr.pivot(minor)
    need(check(minor,proof)==proof['rank'],'second determinant')
    s=mr.spectrum(u)
    e=s.pop('energy')
    energy=e/float(cl.GRID**2)
    record=dict(proof=proof,energy=energy,spectrum=s,
                movement=math.sqrt(energy/db),word_changes=int(np.count_nonzero(u)),
                displacement_sha=hashlib.sha256(u.astype('<i4',copy=False).tobytes()).hexdigest(),
                max_step=int(abs(u).max()))
    return record


def image_gap(first,second):
    sq=0.
    for i in range(0,len(first),64):
        diff=first[i:i+64].astype(np.float64)-second[i:i+64]
        sq+=float(np.vdot(diff,diff))
    return sq


def geometry(base,here,prior,folder,group,role):
    db={k:norm2(w) for k,w in prior.items()}
    result={}
    cert=[]
    for kind in MODES:
        label=kind+'-'+role
        packet=(folder/(label+'.bin')).read_bytes()
        need(verify(load(folder/(label+'-fit.json')),packet) and
             header(packet,group,kind)==packet,'packet binding')
        install=here.move([packet])
        saved=load(folder/(label+'.json'))
        need(install['states']==saved['sha'],'training matrix reproduction')
        rep={k:word_report(db[k],prior[k],here.matrices[k]) for k in SITES}
        for k,m in rep.items():
            cert.append(m['proof']['rank'])
            need(m['word_changes']==install['counts'][k][-1],'moved words')
        en=sum(r['energy'] for r in rep.values())
        terms={}
        # Snapshot in the detached diagnostic for energy accounting only.
        if kind in OFF:
            frozen={k:x.copy() for k,x in here.matrices.items()}
            for name in OFF[kind]:
                v=header(packet,group,kind,name)
                move=here.move([v])
                test=load(folder/(label+'-'+name+'.json'))
                need(move['states']==test['sha'],'disabled component hash')
                gap={k:image_gap(here.matrices[k],frozen[k]) for k in SITES}
                terms[name]=dict(site=gap,total=ratio(sum(gap.values()),en),
                        share={k:ratio(val,rep[k]['energy']) for k,val in gap.items()},
                        sha=move['states'])
            del frozen
        returned=here.move([])
        need(returned['states']==base,'cycle')
        result[kind]=dict(packet=cl.sha(packet).hex(),parameters=len(packet),
              weight_sha=install['states'],details=rep,removed=terms,
              measured_sites=len(rep),energy=en,movement=math.sqrt(en/sum(db.values())))
        print(group,role,kind,'leading rank at least',cert[-3:],'rank four omitted (%)',
              [round(100*rep[k]['spectrum']['tail'][2],4) for k in SITES],file=sys.stderr,flush=True)
    return result


def run(m,roots):
    base=cl.anchors(m)
    p=load('domain.json')
    need(base==p['sha'] and sorted(m)==list(SITES),'input images')
    here=cl.Runtime({k:v.copy() for k,v in m.items()},os.environ['LIFT'])
    results={}
    for path in roots:
        root=Path(path)
        need(load(root/'start.json')['root']==base==load(root/'final.json')['sha'],'envelope')
        cfg=load(root/'enrollment.json')
        entry={}
        for group in cfg['groups']:
            need(group in SPEC,'group')
            entry[group]={role:geometry(base,here,m,root/group,group,role) for role in cfg['admitted']}
        need(root.name not in results,'repeated run')
        results[root.name]=entry
    need(bool(results) and here.sha==cl.anchors(m)==cl.anchors(here.matrices)==base and not here.active,'independent root')
    return dict(base=base,entries=results,modulus=mr.P,minor=mr.ORDER,end=here.sha,
                grid=cl.GRID,offline=True)


if __name__=='__main__':
    need(len(sys.argv)>1,'trial directory')
    data=receive(sys.stdin.buffer,load('domain.json'))
    print(json.dumps(run(data,sys.argv[1:]),indent=1,sort_keys=True,allow_nan=False))
