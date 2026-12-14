"""Independent receipt grader. Only standard library. Fractions for all gate decisions."""
from fractions import Fraction as F
from pathlib import Path
from statistics import median
import json,math,sys
SITES=(4,6,7,8,9,10,13,14,16,18,19,20,22)
EXACT=(3,4,5,8)
ARMS=('direct','wide','plane','fixed','full','normalized')
def read(p):return json.loads(Path(p).read_bytes())
def need(x,m):
    if not x:raise ValueError(m)
def pin(s):return len(s)==64 and len(bytes.fromhex(s))==32
def valid(cost):
    need(pin(cost['sha']) and cost['seconds']>=sum(cost[k] for k in
         ('preflight_s','commit_s','prior_and_decode_s'))>0 and cost['factor_bytes']>0 and cost['verify_s']>0,'costs')

def check_one(z,old,j,s,v):
    need(z['site']==s==old['site'] and z['index']==j==old['index'],'identity')
    need(z['initial']==v['initial']==v['final'] and v['axis_sha']==z['axis'] and
         z['raw']==v['raw'] and all(z[k]==old[k] for k in ('repo','commit','initial','raw')) and
         z['factor']==old['factor_sha'] and z['source']==old['source']['model']['sha256'] and
         z['target']==old['target_sha'] and z['source_factor_bytes']>0,'pins')
    need(z['bits']==old['bounds']['bits'] and z['energy']==old['bounds']['target']>0,'target')
    need(set(z['arms'])==set(ARMS) and z['seconds']>0,'order')
    for key,cap in [('direct',32),('wide',38)]:
        fit=z['fit'][key]
        need(1<=fit['terms']<=28 and fit['terms']<=fit['units']<=cap and fit['seconds']>0,'allocation')
    for key in ARMS:
        a=z['arms'][key]
        need(a['packet_bytes']==dict(wide=25792,full=0).get(key,21760),'packet length')
        if key!='full':need(pin(a['packet_sha']),'hash')
        o=a['reference']
        if key!='normalized':
            valid(a['install'])
            need(a['install']['rejected']==o['rejected'],'preflight')
        if o['rejected'] is not None:
            need(0<=o['rejected']<2304 and 'undo' not in a,'rejection')
            if key!='normalized':need(a['install']['sha']==z['initial'],'atomicity')
            continue
        need(all(o[k]==z[k] for k in ('target','bits','energy')) and pin(o['sha']) and
            o['length_bits']==z['bits']+32 and 0<=o['length_lo']<=o['length_hi'] and
            min(o['error'],o['move'])>=0 and 0<=o['changed']<=2304*3072 and
            all(type(o[k])==int for k in ('error','move','length_lo','length_hi','changed')),'measurement')
        if key!='normalized':
            valid(a['undo'])
            need(a['install']['sha']==o['sha'] and a['undo']['rejected'] is None and
                 a['undo']['sha']==z['initial'],'finite inverse')
    direct=old['arms']['phase_turn']
    need(z['arms']['direct']['packet_sha']==direct['packet_sha']==z['arms']['normalized']['packet_sha'] and
         z['arms']['direct']['reference']['error']==direct['exact'] and
         z['arms']['direct']['install']['sha']==direct['apply']['sha'],'ordinary replay')

def stacks(source,rows):
    unique=passed=reject=transitions=0
    for s in SITES:
        v=read(source/str(s)/'stack.json')
        need(v['site']==s and v['axis_bytes']==39232 and pin(v['axis_sha']) and v['axis_s']>0,'axis')
        roots={j:rows[j,s]['arms']['plane']['install']['sha'] for j in (6,8)}
        roots[0]=v['initial']
        outcomes=[]
        for j,k in [(6,8),(8,6)]:
            trail=v['transitions'][str(j)+str(k)]
            need(len(trail)<=6,'trail')
            last=v['initial']
            targets=(j,None,j,0,k,0)
            for i,r in enumerate(trail):
                valid(r)
                need(r['before']==last,'chain')
                transitions+=1
                if r['rejected'] is not None:
                    need(r['sha']==last and i in (0,1,4) and r['op']==(j,k,-k,-j,k,-k)[i],'rejection')
                    reject+=1
                    if i==1:
                        need(len(trail)==3 and trail[2]['op']==-j and trail[2]['before']==last and
                              trail[2]['sha']==roots[0] and trail[2]['rejected'] is None,'recovery')
                        last=roots[0]
                        transitions+=1
                    else:need(len(trail)==i+1,'rejection exit')
                    break
                need(r['op']==(j,k,-k,-j,k,-k)[i],'stack chronology')
                if targets[i] is not None:need(r['sha']==roots[targets[i]],'retained state')
                last=r['sha']
            else:
                need(len(trail)==6,'incomplete')
                passed+=1
                outcomes.append(trail[1]['sha'])
            need(last==v['initial']==v['final'],'restored')
        unique+=len(set(outcomes))==2
    return dict(passed=passed,rejected=reject,different_order=unique,transitions=transitions)

def grade(source):
    prior=read('../radius/verdict.json')['primary']
    need(prior['sites']==list(SITES) and [int(k) for k,r in prior['releases'].items()
        if 'q14' not in r['below']['four8']]==list(EXACT),'geometry roster')
    rows={}
    result=[]
    faults=[]
    successes=0
    for j in range(1,10):
        loss={m:F(0) for m in (*ARMS,'turn_bound','four8')}
        move,lo,hi=({m:F(0) for m in ARMS} for _ in range(3))
        total=F(0)
        fail=set()
        for s in SITES:
            f=Path(str(s))/f'{j:02d}.json'
            z=rows[j,s]=read(source/f)
            old=read(Path('../radius/measured')/f)
            check_one(z,old,j,s,read(source/str(s)/'stack.json'))
            unit=F(1,1<<z['bits'])
            total+=unit*z['energy']
            limit=old['bounds']['q14']
            if j in EXACT:
                bound=read(Path('../phase_exact/measured')/f)
                need(bound['bits']==z['bits'] and bound['initial']==z['initial'] and
                    bound['factor']==z['factor'] and bound['target']==z['target'],'finite optimum')
                limit=bound['arms']['wide']['score']
            loss['turn_bound']+=unit*limit
            loss['four8']+=unit*old['arms']['four8']['exact']
            for m,a in z['arms'].items():
                r=a['reference']
                if r['rejected'] is not None:
                    faults.append([j,s,m,r['rejected']])
                    fail.add(m)
                    continue
                successes+=m!='normalized'
                loss[m]+=unit*r['error']
                move[m]+=unit*r['move']
                lo[m]+=unit*r['length_lo']/(1<<32)
                hi[m]+=unit*r['length_hi']/(1<<32)
        comp={k:('plane' not in fail and k not in fail and loss['plane']<loss[k]) for k in loss if k!='plane'}
        comp['within10']=not fail.intersection(('plane','direct')) and 100*loss['plane']<121*loss['direct']
        comp['double']=not fail.intersection(('plane','direct')) and 4*hi['plane']<lo['direct']
        def scaled(t):return {k:math.sqrt(x/total) if k not in fail else None for k,x in t.items()}
        result.append(dict(index=j,repo=z['repo'],finite=j in EXACT,error=scaled(loss),movement=scaled(move),
             lower=scaled(lo),upper=scaled(hi),comparisons=comp))
    st=stacks(source,rows)
    timing=read(source/'timing.json')
    need(0<timing['acquisition_s']<timing['elapsed_s']<7200 and timing['peak_rss']>0,'control')
    counts={k:sum(r['comparisons'][k] for r in result) for k in result[0]['comparisons']}
    costs={m:{k:median(z['arms'][m][k]['seconds']*1000 for z in rows.values() if k in z['arms'][m])
             for k in ('install','undo') if any(k in z['arms'][m] for z in rows.values())}
             for m in ARMS[:-1]}
    return dict(arms=list(ARMS),releases=result,counts=counts,stacks=st,applications=successes,failures=faults,
       primary=not faults and st['passed']==26 and all(counts[k]==9 for k in ('turn_bound','four8','fixed','within10')),
       norm_preserved=counts['double']==9,translation_superiority=counts['direct']==counts['wide']==9,
       median_ms=costs)
if __name__=='__main__':print(json.dumps(grade(Path(sys.argv[1])),indent=2,sort_keys=True,allow_nan=False))
