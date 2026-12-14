"""Integer-only comparison for every exclusion. Re-evaluate the per-pair examples separately."""
from fractions import Fraction as F
from pathlib import Path
import json,math,sys
SITES=(4,6,7,8,9,10,13,14,16,18,19,20,22)
IDS=(3,4,5,8)
OLD=Path('../radius')
def read(p):return json.loads(Path(p).read_bytes())
def need(c,m):
    if not c:raise ValueError(m)
def pin(z):return len(z)==64 and len(bytes.fromhex(z))==32
def check(z,prior,s,j):
    need(z['index']==j==prior['index'] and z['site']==s==prior['site'],'site')
    need(all(z[k]==prior[k] for k in ('raw','commit','initial','repo')) and
         z['factor']==prior['factor_sha'] and z['public']==prior['source']['model']['sha256'] and
         z['target']==prior['target_sha'],'receipt')
    bounds=prior['bounds']
    need(bounds['bits']==z['bits'] and bounds['target']==z['energy'],'denominators')
    need(len(z['visits'])==2 and min(z['visits'])>0,'search visits')
    x,y=(z['arms'][m] for m in ('direct','wide'))
    need(bounds['q14']<=y['score']<=x['score']<=z['energy'],'limits')
    n=2304*1536
    need(0<=x['exact_pairs']<=y['exact_pairs']<=n,'hit feasibility')
    for v,size in ((x,n*2+64),(y,n*2+n//2+64)):
        need(v['packet_bytes']==size and pin(v['packet_hash']) and v['undo']['after']==z['initial']
             and z['initial']!=v['apply']['after'] and pin(v['apply']['after']),'deployment')
        need(0<v['changed']<=2*n and type(v['score'])==int and v['score']>0,'error')
        need(all(v[stage][cost]>0 for stage in ('apply','undo')
                 for cost in ('preflight_s','commit_s','check_s','elapsed_s')),'costs')
        need(len(v['sample'])==len(dict(v['sample']))==6 and all(0<=i<n and a>=0 for i,a in v['sample']),'sample')
    for (i,a),(k,b) in zip(x['sample'],y['sample'],strict=True):
        need(i==k and b<=a,'paired examples')

def grade(source):
    prior=read(OLD/'verdict.json')['primary']
    need(prior['sites']==list(SITES) and list(IDS)==[int(k) for k,v in prior['releases'].items()
         if 'q14' not in v['below']['four8']],'scope')
    results=[]
    for j in IDS:
        energies=[]
        for s in SITES:
            z=read(source/str(s)/f'{j:02d}.json')
            old=read(OLD/'measured'/str(s)/f'{j:02d}.json')
            check(z,old,s,j)
            energies.append((z,old))
        def sums(fn):return sum(F(fn(z,r),1<<z['bits']) for z,r in energies)
        values={m:sums(lambda z,r:z['arms'][m]['score']) for m in ('direct','wide')}
        for m in ('four8','phase_turn'):values[m]=sums(lambda z,r:r['arms'][m]['exact'])
        for m in ('q14','ideal','target'):values[m]=sums(lambda z,r:r['bounds'][m])
        results.append(dict(index=j,repo=energies[0][0]['repo'],
            relative={m:math.sqrt(float(x/values['target'])) for m,x in values.items()},
            strict={m:{b:values[m]<values[b] for b in ('direct','wide')} for m in ('four8','phase_turn')},
            hits={m:sum(z['arms'][m]['exact_pairs'] for z,r in energies) for m in ('direct','wide')},
            cases=len(SITES)*2304*1536))
    count={m:{b:sum(rec['strict'][m][b] for rec in results) for b in ('direct','wide')}
            for m in ('four8','phase_turn')}
    timing=read(source/'timing.json')
    need(0<timing['acquisition_s']<timing['elapsed_s']<7200,'limit')
    return dict(records=results,comparisons=count,previous=prior['beat_q14'],
                total={mode:prior['beat_q14']+number for mode,number in count['four8'].items()},
                both_excluded=count['four8']['wide']==4,applications=104,sampled_pairs=312)
if __name__=='__main__':print(json.dumps(grade(Path(sys.argv[1])),indent=2,sort_keys=True))
