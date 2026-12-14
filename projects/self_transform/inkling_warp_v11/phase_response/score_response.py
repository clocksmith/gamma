"""Score the numeric receipts without torch, numpy, model code, factors or hidden inputs."""
import hashlib,json,math,statistics,sys
from pathlib import Path

PRIOR=(11,17,23)
NEW=(5,12,15,21)
SITES=PRIOR+NEW
VS=('four8','byte4','geometric','response','diagonal','permute','hadamard')
CANDIDATES=('phase','twist','sine')
ALL=VS+CANDIDATES
FILES=range(1,10)

def check(b,what):
    if not b:raise ValueError(what)
def read(f):return json.loads(Path(f).read_bytes())
def good(d):return isinstance(d,str) and len(d)==64 and len(bytes.fromhex(d))==32
def geo(x):return math.exp(statistics.mean(math.log(z) for z in x))
def pos(x):return x>0 and math.isfinite(x)
def load(folder):
    return {(s,j):read(folder/str(s)/f'{j:02d}.json') for s in SITES for j in FILES}
def metric(rows,arm):
    """Aggregate response and weight energies independently. No averaging relative layer errors."""
    def sse(row):
        return row['arms'][arm]['apply']['sse'] if arm!='direct' else row['direct_sse']
    def xx(row):
        return row['arms'][arm]['apply']['errors'] if arm!='direct' else row['direct_errors']
    e=sum(sum(xx(r)) for r in rows)
    w=sum(sse(r) for r in rows)
    return dict(response=math.sqrt(e/sum(sum(r['energy']) for r in rows)),
                weight=math.sqrt(w/sum(r['ss'] for r in rows)))

def pick(root):
    graph=load(root/'fit')
    totals={a:geo(metric([graph[s,j]],a)['response'] for s in PRIOR for j in FILES)
            for a in CANDIDATES}
    h=hashlib.sha256()
    for s in SITES:
        for j in FILES:
            h.update(hashlib.sha256((root/'fit'/str(s)/f'{j:02d}.json').read_bytes()).digest())
    return dict(winner=min(totals,key=totals.get),development=totals,sha=h.hexdigest(),records=63,
                packet_count=sum(len(r['arms']) for r in graph.values()))

def inspect(a,b,arm,expected):
    st=a['fit'][arm]
    n=st['terms']
    check(1<=n<=28 and st['fit_s']>0,'terms')
    if arm in ALL[2:]:
        rates=st['rates']
        check(sum(x>0 for x in rates)==n and all(0<=x<=6 for x in rates) and len(rates)<=28,'assignment')
        check(sum(rates)<=(31 if arm in ALL[4:] else 32),'rate')
        tr=st['sse'] if arm=='geometric' else st['loss']
        check(len(tr)==(6 if arm=='geometric' else 4) and all(map(pos,tr)) and
              all(y<=x*(1.+1.e-9) for x,y in zip(tr,tr[1:])),'trace')
        if arm!='geometric':
            check(st['blocks']==24*n and 0<=st['changed_shapes']<=24*n and
                  0<=st['changed_amplitudes']<=24*n,'word count')
            check([x%8 for x,y in st['descriptors']]==[x for x in rates if x] and
                  all(x%8==y%8 for x,y in st['descriptors']),'descriptor')
    else:check(n=={'byte4':4,'four8':8}[arm],'fixed rank')
    for r in (a,b):
        z=r['arms'][arm]
        f,i=z['apply'],z['undo']
        check(z['packet_bytes']==21760 and good(z['packet_sha']),'storage')
        check(f['mode']==arm==i['mode'] and f['expanded']==i['expanded']==n*5376*8,'expansion')
        check(good(f['sha']) and r['initial']!=f['sha'] and i['sha']==r['initial'],'inverse')
        check(0<f['changed']<=7077888 and 0<f['peak']<=32768,'no-op or overflow')
        check(pos(f['sse']) and f['sse']>=r['direct_sse']-1.e-11*r['ss'],'weight lower bound')
        check(len(f['errors'])==len(r['energy']) and all(map(pos,f['errors'])),'response')
        for z1 in (f,i):
            check(all(z1[t]>0 for t in ('decode_s','preflight_s','commit_measure_s','check_s')) and
                  math.isclose(z1['total_s'],sum(z1[t] for t in
                  ('decode_s','preflight_s','commit_measure_s','check_s')),rel_tol=1.e-10),'timing')
    u,v=a['arms'][arm],b['arms'][arm]
    check(u['packet_sha']==v['packet_sha'] and all(u['apply'][k]==v['apply'][k]
          for k in ('sha','changed','peak','sse')),'same deployment')
    if expected:check(expected==u['apply']['sha'],'previous arm changed')

def audit(root,fit,shift):
    sources=read('../peft_check/results.json')['rows'][:9]
    check(len(sources)==9,'nine source identities')
    seen=set()
    for s in SITES:
        for j in FILES:
            a,b=fit[s,j],shift[s,j]
            prior=read(f'../complex_budget/measured/{s}/{j:02d}.json') if s in PRIOR else None
            ref=sources[j-1]
            check(a['study']=='fit' and b['study']=='transfer' and 'fit' not in b,'partition')
            check(a['index']==j and a['site']==s and a['repo']==ref['repo'] and
                  a['commit']==ref['commit'] and ref['attention_only'],'publisher')
            check(a['source']['config']['sha256']==ref['config_sha'] and
                  a['source']['model']['bytes']==ref['header_bytes']+ref['payload_bytes']+8,
                  'source length')
            spectra=read(f'../peft_live/spectra/{j:02d}.json')
            sig=spectra['singular'][f'model.layers.{s}.self_attn.o_proj.linear.weight']
            check(a['source']['model']['sha256']==spectra['file_sha'] and
                  math.isclose(a['ss'],math.fsum(v*v for v in sig),rel_tol=1.e-8),'source')
            check(all(a[x]==b[x] for x in ('repo','commit','source','factor_sha','index','site',
                                          'projector_sha','initial','ss','direct_sse')),'source mismatch')
            check(a['initial']==fit[s,1]['initial'] and all(good(a[k]) for k in
                  ('initial','factor_sha','projector_sha')),'projection')
            check(math.isclose(a['rho']*sum(a['energy']),a['ss'],rel_tol=1.e-9),'balancing')
            for r in (a,b):
                check(good(r['input_sha']) and r['input_sha'] not in seen,'reused input')
                seen.add(r['input_sha'])
                check(pos(r['ss']) and 0<r['direct_sse']<r['ss'] and set(r['arms'])==set(ALL),'target')
                check(len(r['energy'])==len(r['direct_errors'])==(3 if s in (11,12,15,17) else 1)
                      and all(map(pos,r['energy']+r['direct_errors'])),'coverage')
            if prior:
                check(a['initial']==prior['initial'] and a['factor_sha']==prior['factor_sha'] and
                      a['source']['model']['sha256']==prior['source']['model']['sha256'],'old source')
            for arm in ALL:
                ref=prior['arms']['phase_turn' if arm=='geometric' else arm]['apply']['sha'] if (
                     prior and arm in ALL[:3]) else None
                inspect(a,b,arm,ref)
    check(len(seen)==126,'coverage')

def compare(records,layers,winner):
    releases=[]
    groups={}
    for j in FILES:
        subset=[records[s,j] for s in layers]
        metrics={arm:metric(subset,arm) for arm in (*ALL,'direct')}
        control=min(VS,key=lambda x:metrics[x]['response'])
        ratio={k:metrics[winner][k]/metrics[control][k] for k in ('response','weight')}
        publisher=subset[0]['repo'].split('/')[0]
        releases.append(dict(index=j,repo=subset[0]['repo'],scores=metrics,control=control,ratio=ratio))
        groups.setdefault(publisher,[]).append(ratio)
    check(sorted(map(len,groups.values()))==[1]*6+[3],'publisher groups')
    grouped={k:{key:geo(z[key] for z in xs) for key in ('response','weight')} for k,xs in groups.items()}
    avg={k:geo(x[k] for x in grouped.values()) for k in ('response','weight')}
    return dict(releases=releases,groups=grouped,ratios=avg,
                wins=sum(z['response']<1 for z in grouped.values()),
                by_arm={a:{k:geo(r['scores'][a][k] for r in releases) for k in ('response','weight')}
                        for a in (*ALL,'direct')})

def decide(z):
    gates=dict(every_publisher=z['wins']==7,response=z['ratios']['response']<=.95,
               weight=z['ratios']['weight']<=1.05)
    return dict(gates=gates,pass_response=all(gates.values()))
def score(root):
    choice=pick(root)
    check(read(root/'selection.json')==choice and choice['packet_count']==630,'replay selection')
    winner=choice['winner']
    f,h=load(root/'fit'),load(root/'transfer')
    audit(root,f,h)
    t=read(root/'timing.json')
    check(t['bank_bytes']==630*21760 and t['map_bytes']==6144 and 0<t['elapsed_s']<7200,'run bounds')
    primary=compare(h,NEW,winner)
    return dict(selection=choice,primary=primary,**decide(primary),layer_transfer={
                  str(s):compare(h,[s],winner)['by_arm'] for s in SITES},
                prior=compare(h,PRIOR,winner),calibration=compare(f,NEW,winner),
                inverses=1260,previous_deployments=81)

if __name__=='__main__':
    print(json.dumps(score(Path(sys.argv[1])),sort_keys=True,indent=2,allow_nan=False))
