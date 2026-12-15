"""Receipt replay. Imports neither the C writer nor its Python owner."""
from __future__ import annotations
import hashlib,json,math,statistics,sys
from pathlib import Path

NAMES=('', 'A','B','AB','C','AC','BC','ABC')
PATH=[0]+[1,3,7,6,4,5,2,7,1,0]*10+[-1]
SOURCE=('11','17','23')
REPEAT=['inside','side']


def read(path):
    return json.loads(Path(path).read_text())


def check(x,why):
    if not x:raise ValueError(why)


def metrics(values):
    check(all(type(v)==int and v>0 for v in values),'positive clock')
    s=sorted(values)
    return dict(n=len(s),median_ms=statistics.median(s)/1e6,
                p99_ms=s[math.ceil(len(s)*.99)-1]/1e6,max_ms=s[-1]/1e6,under20=sum(v<20000000 for v in values))


def direct(r):
    pinned=read('../integer_bridge/grouped.json')['sites']
    data=r['sites']
    for s in SOURCE:
        a=data[s]
        check(a['source']==pinned[s]['source'] and a['exponents']==pinned[s]['shifts'],'source or step')
        check(-23<=a['emin']<=a['emax']<=-8,'scale')
        check(-32768<=a['extrema'][0]<a['extrema'][1]<=32767,'row bounds')
        check(-(1<<24)<a['deep'][0]<a['deep'][1]<(1<<24),'reference')
    result={}
    for tag in REPEAT:
        ratios={}
        for m in NAMES[1:]:
            t=[data[s]['results'][tag][m] for s in SOURCE]
            den=sum(v['energy'] for v in t)
            err=sum(v['error'] for v in t)
            check(den>0 and err>=0 and math.isfinite(den) and math.isfinite(err),'norm')
            ratios[m]=dict(changed=sum(v['changed'] for v in t),relative=math.sqrt(err/den),
                           layer_relative=[math.sqrt(v['error']/v['energy']) for v in t],
                           peak=max(v['peak'] for v in t))
        different={k:sum(data[s]['commutator'][tag][k] for s in SOURCE) for k in ['AB','AC','BC']}
        result[tag]=dict(states=ratios,swap=different,fidelity=all(v['relative']<=.05 for v in ratios.values()))
    return result


def audit(report,log,prior=None):
    timed=log['timed']
    check(type(timed)==bool and (prior is None or not prior['timed']),'mode')
    check(log['packets']==report['packets'] and log['source']==[report['sites'][s]['source'] for s in SOURCE],'provenance')
    check(log['lanes'] in (1,16) and log['team'] in (1,6),'device')
    if prior:check(timed,'base for clock')
    check([c['mode'] for c in log['runs']]==(REPEAT+REPEAT[::-1] if timed else REPEAT),'order')
    records={}
    if prior:
        for x in prior['runs']:records[x['mode']]=[m[2] for m in x['moves']]
    runs=[]
    for case in log['runs']:
        tag=case['mode']
        seq=case['moves']
        check([m[0] for m in seq]==PATH and case['exit']==log['source'],'path')
        b=case['bytes']
        check(b['live']==42467328 and b['packets']==3*4092 and b['exponents']==6912 and
              b['coefficients']==3456 and b['merkle']==7040 and b['sine_table']==4096 and
              b['references']==1152 and b['ledger']==2592 and
              b['external']==(196756 if tag=='side' else 0) and b['offsets']==(868 if tag=='side' else 0),
              'storage')
        check(case['registration_ns']>=case['proof_ns']+case['startup_ns']>0,'startup clock')
        roots=[row[2] for row in seq]
        check(records.setdefault(tag,roots)==roots,'second run disagrees')
        aux=set()
        by_state={}
        for k,duration,digest in seq:
            check(type(duration)==int and duration>0 and len(bytes.fromhex(digest))==128,'stamp format')
            check(by_state.setdefault(k,digest)==digest,'path-dependent')
            if k==-1:continue
            want=''.join(report['sites'][s]['results'][tag][NAMES[k]]['tree'] for s in SOURCE)
            check(want==digest[:192],'direct C vs Python')
            aux.add(digest[192:])
        check(len(by_state)==9 and len(set(by_state.values()))==9 and len(aux)==1,'distinct roots and fixed metadata')
        if tag=='inside':check(seq[-1][2][192:] in aux,'exponent digest')
        else:check(seq[-1][2][192:] not in aux,'side must clear')
        peeled=[m[1] for prev,m in zip(seq,seq[1:]) if prev[0]==7 and m[0]==6]
        check(len(peeled)==10,'oldest removals')
        r=dict(mode=tag,verified=100,peels=10,bf16_exit=True,bytes=b,
               moves_sha256=hashlib.sha256(bytes.fromhex(''.join(roots))).hexdigest())
        if timed:
            r.update(entry_ms=seq[0][1]/1e6,exit_ms=seq[-1][1]/1e6,
                     registration_ms=case['registration_ns']/1e6,proof_ms=case['proof_ns']/1e6,
                     changes=metrics([v[1] for v in seq[1:-1]]),oldest=metrics(peeled))
        runs.append(r)
    return dict(timed=timed,runs=runs,host=log['host'],team=log['team'],lanes=log['lanes'],
                speed=({tag:all(r['changes']['under20']==100 for r in runs if r['mode']==tag)
                             for tag in REPEAT} if timed else None))


def report(folder):
    ref=read('destinations.json')
    mac=read('checked-mac.json')
    check(not mac['timed'],'Mac correctness')
    out=dict(numerical=direct(ref),check=audit(ref,mac))
    if folder:
        other=read(Path(folder)/'checked.json')
        check(not other['timed'],'native correctness')
        out['native']=audit(ref,other)
        check([x['moves_sha256'] for x in out['native']['runs']]==[x['moves_sha256'] for x in out['check']['runs']],
              'cross-machine')
        out['clock']=audit(ref,read(Path(folder)/'speed.json'),other)
    return out


if __name__=='__main__':
    print(json.dumps(report(*sys.argv[1:]) if len(sys.argv)>1 else report(None),indent=1,
                     sort_keys=True,allow_nan=False))
