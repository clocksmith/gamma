"""Independent scoring from digest and integer records, without neural-network libraries."""
import hashlib,json,math,statistics,sys
from pathlib import Path
from fractions import Fraction as F
SITES=tuple(range(4,24))
OLD=(11,17,23)
TAPS=(5,11,12,15,17,21,23)
NEW=tuple(x for x in SITES if x not in TAPS)
ARMS=('four8','byte4','vector_turn','phase_turn','phase_turn_live')
FLOORS=('ideal','upper','lift','q14','four','gain','rounded_gain')
def read(p):return json.loads(Path(p).read_bytes())
def need(ok,msg):
    if not ok:raise ValueError(msg)
def digest(s):return len(s)==64 and len(bytes.fromhex(s))==32
def same(x,y):return math.isclose(x,y,rel_tol=1e-8)
def geo(values):return math.exp(statistics.mean(map(math.log,values)))
def verify(root):
    start=read('../peft_live/receipts/start.json')['projection']
    rows={}
    replay=0
    for j in range(1,10):
        archive=read(f'../peft_live/receipts/item-{j:02d}.json')
        spec=read(f'../peft_live/spectra/{j:02d}.json')
        for layer in SITES:
            name=f'model.layers.{layer}.self_attn.o_proj.linear.weight'
            z=read(root/str(layer)/f'{j:02d}.json')
            need(z['index']==j and z['site']==layer and z['repo']==spec['repo']
                 and z['commit']==spec['commit'] and z['source']['model']['sha256']==spec['file_sha'],'file')
            need(z['target_sha']==archive['direct']['apply']['state']['codes'][name],'deployed target')
            need(start[name]['shape']==[2304,3072] and digest(start[name]['code_sha']),'base matrix')
            need(digest(z['factor_sha']) and digest(z['initial']) and digest(z['raw']),'digest')
            need(same(z['ss'],math.fsum(x*x for x in spec['singular'][name])),'squared norm')
            b=z['bounds']
            need(set(b)=={'bits','target',*FLOORS} and all(type(x)==int and x>=0 for x in b.values()),'integers')
            need(20<=b['bits']<=320 and b['target']>0,'scale')
            need(b['upper']>=b['ideal']>=b['gain']>=b['rounded_gain'] and
                 b['target']>=b['ideal']>=b['lift']>=b['q14']>=b['four'],'bound order')
            need(set(z['arms'])==set(ARMS),'found methods')
            prior=read(f'../complex_budget/measured/{layer}/{j:02d}.json') if layer in OLD else None
            fit=read(f'../phase_response/measured/fit/{layer}/{j:02d}.json') if layer in TAPS else None
            for arm,r in z['arms'].items():
                need(r['packet_bytes']==21760 and digest(r['packet_sha']),'payload')
                need(r['undo']['sha']==z['initial']!=r['apply']['sha'] and digest(r['apply']['sha']),'inverse')
                need(type(r['exact'])==int and r['exact']>=0,'deployed error')
                need(0<r['apply']['peak']<=32768 and 0<r['apply']['changed']<=7077888,'application')
                need(r['apply']['total_s']>0 and r['undo']['total_s']>0 and r['fit']['fit_s']>0,'timing')
                need(same(r['relative']**2*z['ss'],r['apply']['sse']),'float target error')
                if prior:
                    need(all(r[k]==prior['arms'][arm][k] for k in ('packet_sha','packet_bytes')) and
                         r['apply']['sha']==prior['arms'][arm]['apply']['sha'],'original program')
                    replay+=1
                if fit and arm in ('four8','byte4','phase_turn'):
                    name2='geometric' if arm=='phase_turn' else arm
                    need(r['apply']['sha']==fit['arms'][name2]['apply']['sha'],'calibrated study control')
                    replay+=1
                for other in (prior,fit):
                    if other:need(all(z[k]==other[k] for k in ('factor_sha','initial')) and
                                  z['raw']==other['projector_sha'],'projection input')
            need(z['arms']['phase_turn']['fit']==z['arms']['phase_turn_live']['fit'],'different turns')
            if j>1:
                first=rows[1,layer]
                need(first['raw']==z['raw'] and first['initial']==z['initial'],'base')
            rows[j,layer]=z
    need(replay==324,'overlap')
    return rows

def pooled(records):
    t=sum(F(z['bounds']['target'],1<<z['bounds']['bits']) for z in records)
    N=(*ARMS,*FLOORS)
    def value(z,k):
        v=z['bounds'][k] if k in FLOORS else z['arms'][k]['exact']
        return F(v,1<<z['bounds']['bits'])
    loss={k:sum(value(z,k) for z in records) for k in N}
    sq=sum(z['ss'] for z in records)
    real={k:math.sqrt(sum(z['arms'][k]['apply']['sse'] for z in records)/sq) for k in ARMS}
    # All inequality verdicts against radius bounds are exact and use strict comparisons.
    return dict(relative={k:math.sqrt(float(v/t)) for k,v in loss.items()},
                below={k:[s for s in FLOORS if loss[k]<loss[s]] for k in ARMS},real=real,
                conventional=min(ARMS[:3],key=lambda key:real[key]))

def panel(rows,sites):
    releases={}
    pub={}
    for j in range(1,10):
        now=[rows[j,s] for s in sites]
        name=now[0]['repo']
        v=pooled(now)
        releases[str(j)]=dict(repo=name,**v)
        a=v['real']
        pub.setdefault(name.split('/')[0],[]).append({
            'phase_vector':a['phase_turn']/a['vector_turn'],
            'phase_best':a['phase_turn']/a[v['conventional']],
            'live_field':a['phase_turn_live']/a['phase_turn']})
    need(len(pub)==7,'groups')
    groups={k:{a:geo(x[a] for x in items) for a in items[0]} for k,items in pub.items()}
    failures={k:[f'{j}/{s}' for j in range(1,10) for s in sites if
                 rows[j,s]['arms']['four8']['exact']>=rows[j,s]['bounds'][k]] for k in ('q14','four','rounded_gain')}
    return dict(releases=releases,groups=groups,sites=list(sites),exceptions=failures,
        beat_q14=sum('q14' in row['below']['four8'] for row in releases.values()),
        phase_margin=sum(v['phase_vector']<=.99 for v in groups.values()))
def decide(folder):
    timing=read(folder/'timing.json')
    need(0<timing['preparation_s']<timing['elapsed_s']<7200,'time')
    rows=verify(folder)
    new,all_sites=panel(rows,NEW),panel(rows,SITES)
    return dict(primary=new,all=all_sites,retire_rotation=new['beat_q14']==9,
                phase_pass=new['phase_margin']==7,install_undo=900,overlap=324)
if __name__=='__main__':
    print(json.dumps(decide(Path(sys.argv[1])),indent=2,sort_keys=True,allow_nan=False))
