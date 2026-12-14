"""Independent accounting from site multiplicities, terminal hashes and costs."""
import hashlib,json,math,sys
from pathlib import Path
from collections import Counter

def must(ok,msg):
    if not ok:raise ValueError(msg)
def read(p):return json.loads(Path(p).read_bytes())
def pin(v):
    must(len(v)==64 and len(bytes.fromhex(v))==32,'pin')
    return v

def capacity_report(root):
    ledger=read(root/'projections.json')
    source=read(root/'source.json')
    env=read(root/'environment.json')
    a=read('../peft_check/results.json')['rows'][5]
    p=read('../peft_check/pins.json')[5]
    must(source['file']==p['files']['adapter_model.safetensors']['sha256'] and source['revision']==a['commit']
         and source['repo']==a['repo'] and a['rank']==a['alpha']==32,'source')
    actual={f"model.layers.{i}.{name}.weight":[v['B'][0],v['A'][1]]
            for name,v in a['groups'].items() for i in v['layers']}
    required=sorted(actual,key=lambda s:(int(s.split('.')[2]),s))
    must([x['key'] for x in ledger]==required and len(actual)==120,'all projections')
    must(source['projections']==a['mapped_fp16_bytes']==sum(2*u*v for u,v in actual.values()),'base bytes')
    must(source['factor_bytes']==a['payload_bytes']==sum(64*(u+v) for u,v in actual.values()),'factor bytes')
    must(env['rss']<4*1024**3 and env['wall_s']<7200,'resources')
    rank=32
    generators={'fixed_turns':4**(rank//2),'signs':1<<rank,'perm':math.factorial(rank),
                'turn':math.factorial(rank)<<31,'reflections':math.factorial(rank)<<32,'dyadic':1<<160}
    counts={}
    hist=Counter()
    for v in ledger:
        name=v['key']
        must(v['dimensions']==actual[name] and v['rank']==rank,'site')
        must(v['ordinary']==v['compiled'],'publication order')
        for key in ['raw','initial','publication','canonical','ordinary']:pin(v[key])
        must(v['counts_match']==(v['original_hist']==v['hist']),'known replay')
        h=dict(v['hist'])
        n=math.prod(v['dimensions'])
        must(list(sorted(h.items()))==list(map(tuple,v['hist'])) and sum(h.values())<=n,'multiplicities')
        must(all(2<=m<=8704 and 1<=c<=n for m,c in h.items()),'range')
        must(all(0<=v[k]<=n for k in ['miss_sub','miss_snap','ordinary_changes']),'movement')
        hist.update(h)
        counts[name]=math.prod(m**c for m,c in h.items())
    K=math.prod(m**c for m,c in hist.items())
    must(K==math.prod(counts.values()),'radix product')
    packed=((K-1).bit_length()+7)//8
    decl={k:dict(sites=sum(u<=n for u in counts.values()),joint=K<=n**120,
         floor_bits=(n**120).bit_length()-1,each=n.bit_length()-1)
         for k,n in generators.items()}
    observed={}
    for k in ('external','perm','turn','dyadic'):
        metric=read(root/(k+'.json'))
        if 'rejected' in metric:
            why=metric['rejected']
            must(k!='external' and (not decl[k]['joint'] if why=='whole-class capacity' else
                 (k=='dyadic' and why in ['insufficient exponent range','zero or nonfinite component','nonzero subnormal'])),'eligibility')
            observed[k]=metric
            continue
        must(k=='external' or decl[k]['joint'],'capacity')
        must(metric['initial']==metric['restored'] and len(metric['initial'])==len(metric['active'])==120,'restore')
        changed_factors=changed_weights=0
        for x,y,v in zip(metric['initial'],metric['active'],ledger,strict=True):
            must(pin(x[0])==v['initial'] and pin(y[0])==v['ordinary'],'array states')
            if k!='dyadic':must(pin(x[1])==v['canonical'],'rank axes')
            if k=='external':must(x[1]==y[1],'external factors')
            if x[1]!=pin(y[1]):changed_factors+=1
            if x[0]!=y[0]:changed_weights+=1
        totals={}
        for op in ('install','undo'):
            t=metric[op]
            must(t['side_bytes']==(packed if k=='external' else 0),'stream accounting')
            total=sum(t[s+'_s'] for s in ('pin','preflight','weights','factors','verification'))
            must(total>0 and math.isclose(t['elapsed_s'],total,abs_tol=.000001),'timing')
            totals[op]=total
        verify=metric['ordinary_product']
        must(metric['install']['ops']==metric['undo']['ops'],'operator count')
        observed[k]=dict(matrices=120,changed_factors=changed_factors,changed_weights=changed_weights,
              events=metric['install']['ops'],side=metric['install']['side_bytes'],product=verify['disagree'],
              audit_s=verify['elapsed_s'],elapsed=sum(totals.values()),**totals)
    turn=observed['turn']
    eligible=decl['turn']['joint']
    works=eligible and not turn['product'] and turn['elapsed']<=2*observed['external']['elapsed']
    return dict(sites=len(ledger),capacity=decl,index_bits=(K-1).bit_length(),packed=packed,
            separate_bytes=sum(((u-1).bit_length()+7)//8 for u in counts.values()),aggregate=sorted(hist.items()),
            aliases=sum(hist.values()),per_site={k:(n-1).bit_length() for k,n in counts.items()},
            changed=sum(d['ordinary_changes'] for d in ledger),submiss=sum(d['miss_sub'] for d in ledger),
            snapmiss=sum(d['miss_snap'] for d in ledger),results=observed,
            tests=dict(install=works,signs=works and not decl['perm']['joint'],
                 scaling_matches=observed['dyadic'].get('product')==0))

if __name__=='__main__':
    print(json.dumps(capacity_report(Path(sys.argv[1])),sort_keys=True,indent=2,allow_nan=False))
