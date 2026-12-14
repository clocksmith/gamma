"""Recompute the finite search choices and the full set of projection comparisons."""
from pathlib import Path
from fractions import Fraction
from statistics import median
import json,hashlib,math,sys

ARMS=['direct','binary16','phase16','binary64']
def check(cond,why):
    if not cond:raise ValueError(why)
def read(p):return json.loads(Path(p).read_bytes())
def pin(v):
    check(len(v)==64 and len(bytes.fromhex(v))==32,'digest')
    return v
def sha(b):return hashlib.sha256(b).hexdigest()

def fitting(root):
    data=read(root/'train.json')
    coeff=(root/'generators.bin').read_bytes()
    check(len(coeff)==96 and len(data['standard'])==len(data['other'])==8,'training')
    def score(row,ref):
        check(len(row)==8 and all(n>=0 for n in row),'fit costs')
        return sum(Fraction(k,j) for k,j in zip(row,ref,strict=True))/8
    timing={}
    for i,k in enumerate(ARMS[1:]):
        z=data['runs'][k]
        check(k==z['arm'] and len(z['history'])==96,'candidate count')
        h=z['history']
        records=[]
        for j,candidate in enumerate(h):
            u=bytes.fromhex(candidate['gen'])
            g=4 if k=='phase16' else 2
            m=64 if k=='binary64' else 16
            check(len(u)==32 and all(m<=q<m*g and q&1 for q in u),'code vector')
            if j%24:
                recent=min(range(j-j%24,j),key=records.__getitem__)
                old=bytes.fromhex(h[recent]['gen'])
                check(sum(a!=b for a,b in zip(u,old,strict=True))==4,'candidate change')
            value=score(candidate['costs'],data['standard'])
            check(float(value)==candidate['score'],'training arithmetic')
            records.append(value)
        best=min(range(96),key=records.__getitem__)
        check(best==z['best'] and z['gen']==h[best]['gen']==coeff[32*i:32*i+32].hex()
             and float(records[best])==z['training'],'selection')
        check(float(score(z['test_costs'],data['other']))==z['pilot'],'pilot')
        timing[k]=dict(seconds=z['seconds'],learned=z['training'],diagnostic=z['pilot'],index=best)
    return dict(source=sha(coeff),fit=timing)

def millis(times):
    return {key:val*1000 for key,val in [('first',times[0]),('min',min(times)),('median',median(times)),
           ('p90',sorted(times)[math.ceil(.9*len(times))-1]),('maximum',max(times)),('total',sum(times))]}
def check_duration(v,labels):
    total=sum(v[k+'_s'] for k in labels)
    check(math.isclose(v['seconds'],total,abs_tol=1e-6) and min(v[k+'_s'] for k in labels)>=0,'timing')
def normal(x):return x.split('self_attn.')[1].removesuffix('.weight')

def collect(path):
    stats=fitting(Path('learned'))
    info=read(path/'identity.json')
    source=info['source']
    check(info['config']==stats['source'],'learned paths')
    check(info['elapsed_s']<=10800 and info['peak_writer']<2**32,'resources')
    roster=read('../peft_check/results.json')['rows'][5]
    fixed=read('../peft_check/pins.json')[5]
    check(source['repo']==roster['repo'] and source['revision']==roster['commit']
          and source['file']==fixed['files']['adapter_model.safetensors']['sha256'],'identity')
    known={f"model.layers.{i}.{tag}.weight":[v['B'][0],v['A'][1]]
          for tag,v in roster['groups'].items() for i in v['layers']}
    names=sorted(known,key=lambda k:(int(k.split('.')[2]),k))
    check(len(names)==120 and len(list(path.glob('*.json')))==121,'complete ledger')
    archive=read('../native_gauge/measured/projections.json')
    check([v['key'] for v in archive]==names,'site list')
    records=[]
    accepted=[]
    weights=raw=0
    highs=[0]
    for i,name in enumerate(names):
        z=read(path/f'{i:03d}.json')
        check(i==z['site'] and name==z['key'] and z['shape']==known[name],'names')
        rows,width=z['shape']
        n=rows*width
        length=(rows+width)*64
        raw+=length
        weights+=2*n
        before=z['reference']
        for v in ['initial','casts','adapter','target']:pin(before[v])
        pin(z['bf16'])
        same_site=archive[i]
        check((z['bf16'],before['initial'],before['adapter'],before['target'])==
              tuple(same_site[a] for a in ('raw','initial','publication','ordinary')),
              'different inputs or target from gauge study')
        check(0<before['eligible']<=n and before['energy']>0 and before['error']>=0,'reference')
        check(set(z['methods'])==set(ARMS),'methods')
        same=None
        for k in ARMS:
            obs=z['methods'][k]
            if 'rejected' in obs:
                check(obs['rejected'] in ['strip capacity','capacity or exponent'],'unreported error')
                continue
            a,b=obs['install'],obs['undo']
            check(a['ordinary']==before['target'] and a['casts']==before['casts'],'cast')
            check(pin(a['active'])==b['active'] and b['export']==before['adapter']
                  and b['restored']==before['initial'] and b['arm']==k,'return')
            check(a['frame_bytes']==112*(rows//64) and rows%64==0 and
                  length==b['size']==a['sizes'][0] and min(a['sizes'])==a['stored']
                  and a['codec']==a['sizes'].index(a['stored']),'encoding')
            check(a['rank_bits']<=a['rank_bytes']*8<=a['rank_bits']+7*(rows//64),'padding')
            check(0<=a['changes']<=a['offered']+8*a['frame_bytes']<=before['eligible']
                  and 0<=a['spare'] and a['offered']>=8*(a['stored']+a['rank_bytes']) and
                  a['spare']*(rows//64)<=a['offered']-8*(a['stored']+a['rank_bytes']),'capacity')
            check(0<=a['changes']<=a['cost'] and a['peak']<=a['cost']<=rows*a['peak'] and a['error']>=0,'cost')
            facts=[a[q] for q in ['frame_bytes','rank_bits','rank_bytes','ambiguous','offered','spare',
                                    'spare_without_deflate','codec','stored','sizes']]
            if same is None:same=facts
            check(facts==same,'unequal content')
            check_duration(a,['prepare','preflight','commit','verify'])
            check_duration(b,['extract','preflight','commit','verify'])
            check(obs['elapsed_s']>=a['seconds']+b['sharing_s'] and b['sharing_s']>=b['seconds'],'IPC')
            highs.append(obs['combined_rss'])
        records.append(z)
        accepted.append(same)
    check(max(highs)<2**32 and weights==roster['mapped_fp16_bytes'] and raw==source['factor_bytes']==roster['payload_bytes'],'ledger')
    summary={}
    for k in ARMS:
        arms=[r['methods'][k] for r in records if 'rejected' not in r['methods'][k]]
        m=dict(exact=len(arms),failures=[r['site'] for r in records if 'rejected' in r['methods'][k]])
        if arms:
            m.update(install=millis([a['install']['seconds'] for a in arms]),
              export=millis([a['undo']['sharing_s'] for a in arms]),
              inverse=millis([a['undo']['seconds'] for a in arms]),
              full=millis([a['elapsed_s'] for a in arms]))
        summary[k]=m
    families={}
    for cat in sorted(roster['groups']):
        group=[r for r in records if 'self_attn.'+normal(r['key'])==cat]
        check(len(group)==24,'family')
        norm=sum(v['reference']['energy'] for v in group)
        base=sum(v['reference']['error'] for v in group)
        result={}
        for k in ARMS:
            ready=[v for v in group if 'rejected' not in v['methods'][k]]
            if len(ready)!=24:continue
            error=sum(v['methods'][k]['install']['error'] for v in group)
            worst=max((math.sqrt(v['methods'][k]['install']['error']/v['reference']['error']),v['site']) for v in group)
            result[k]=dict(error=math.sqrt(error/norm),ratio=math.sqrt(error/base),worst=worst,
                 passed=16*error<=25*base,
                 cost=sum(v['methods'][k]['install']['cost'] for v in group),
                 changes=sum(v['methods'][k]['install']['changes'] for v in group),
                 peak=max(v['methods'][k]['install']['peak'] for v in group))
        families[cat]=dict(original=math.sqrt(base/norm),energy=norm,results=result)
    for k,v in summary.items():
        v['valid']=v['exact']==120 and all(g['results'][k]['passed'] for g in families.values())
    tests={'joint':summary['phase16']['valid']}
    for k in ['direct','binary16','binary64']:
        tests[k]=tests['joint'] and summary[k]['exact']==120 and all(
             v['results']['phase16']['cost']*20<=19*v['results'][k]['cost'] for v in families.values())
    tests['distinct']=all(tests.values())
    accepted_data=[v for v in accepted if v is not None]
    details=dict(weight_bytes=weights,factor_bytes=raw,overhead=sum(v[0] for v in accepted_data),
        original_rank_bits=sum(v[1] for v in accepted_data),rank_bytes=sum(v[2] for v in accepted_data),
        raw_fits=sum(v[6]>=0 for v in accepted_data),cases=len(accepted_data),
        compressed=sum(v[8] for v in accepted_data),
        offered=sum(v[4] for v in accepted_data),peak=max(highs),actual_s=info['elapsed_s'])
    return dict(methods=summary,families=families,tests=tests,storage=details,learned=stats)
if __name__=='__main__':
    if len(sys.argv)==1:x=fitting(Path('learned'))
    else:x=collect(Path(sys.argv[1]))
    print(json.dumps(x,allow_nan=False,indent=2,sort_keys=True))
