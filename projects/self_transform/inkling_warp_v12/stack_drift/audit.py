"""Recount histories without executing C or using matrices."""
import json,math,re,sys
from pathlib import Path

N=2304*3072
SITES=('11','17','23')
MODES=['difference','replace','snap']
ARMS=([w+'-'+v for w in ('bf16','fp16','fp32') for v in MODES]+
      ['fp32-difference-idle','fp32-replace-idle','fp32-repair'])


def read(s):return json.loads(Path(s).read_bytes())


def require(v,s):
    if not v:raise ValueError(s)


def stamp(s):return bool(re.fullmatch('[0-9a-f]{64}',s))


def audit(data):
    old=read('../narrow_merge/direct.json')
    promoted=read('../float_merge/measured.json')
    path=read('../narrow_merge/schedule.json')
    expected=[s.split('|')[3].strip() for s in Path('../float_merge/PLAN.md').read_text().splitlines() if '.bin |' in s]
    require(len(expected)==4 and data['factors']==expected,'factors')
    require(not data['synthetic'] and set(data['sites'])==set(SITES) and data['tile']==16,'real')
    require(data['order']==path and len(path)==100 and len(set(path))==16,'order')
    require(data['spot']==9*100*3072*12,'crosscheck')
    rest=[j for j,v in enumerate(path) if not v]
    peel=[j for j,v in enumerate(path) if v=='CV' and path[j-1]=='HCV']
    require(len(rest)==10 and len(peel)==6,'coverage')
    for k,s in data['sites'].items():
        require(set(s['direct'])==set(path) and set(s['trajectories'])==set(ARMS),'labels')
        require(set(s['samples'])=={'0','1136','2288'} and all(map(stamp,s['samples'].values())),'probes')
        for mask,x in s['direct'].items():
            if mask:
                n=old['sites'][k][mask]
                q=promoted['states'][mask][k]
                want=[n['bf16']['ordinary'],n['fp16']['ordinary'],q['hashes']['ordinary'],q['hashes']['local']]
            else:
                want=[old['roots'][k]]*2+[promoted['states']['H'][k]['word_sha']]*2
            require(x==want,'reference '+str((mask,k)))
        for arm,x in s['trajectories'].items():
            records=x['records']
            require(len(records)==100 and stamp(x['last']),'length')
            for i,(bad,after,peak) in enumerate(records):
                require(0<=after<=bad<=N and type(bad)==type(after)==int and
                        math.isfinite(peak) and peak>=0 and (bad or not peak),'statistics')
                if not arm.startswith('fp32'):require(after==bad,'narrow')
                if i in rest and ('snap' in arm or 'idle' in arm):require(after==bad,'idle projection')
            require((x['last']==s['direct'][''][2 if arm.startswith('fp32') else 0])==(records[-1][0]==0),'root')
            require(records[0][0]==0,'first installation')
            if arm=='fp32-repair':require(not any(q[0] for q in records),'broken repair')
    totals={}
    for arm in ARMS:
        steps=[s['trajectories'][arm]['records'] for s in data['sites'].values()]
        states=[(sum(v[0] for v in block),sum(v[1] for v in block),max(v[2] for v in block))
                for block in zip(*steps,strict=True)]
        returns=[states[i][0] for i in rest]
        exports=[states[i][1] for i in rest]
        pulls=[states[i][0] for i in peel]
        wrong=[i+1 for i,q in enumerate(states) if q[0]]
        totals[arm]=dict(live_bytes=(4 if arm.startswith('fp32') else 2)*N*3,
            hits=100-len(wrong),first_miss=min(wrong) if wrong else None,complete=not wrong,
            max_different=max(z[0] for z in states),max_error=max(z[2] for z in states),
            returns=returns,exports=exports,exacts=returns.count(0),peel=pulls,clean=pulls.count(0),final=returns[-1],
            max_idle=max(states[i][2] for i in rest))
    return dict(controls=totals,validations=4*16*3,position_checks=data['spot'],words=3*N)


if __name__=='__main__':print(json.dumps(audit(read('measured.json')),sort_keys=True,indent=1))
