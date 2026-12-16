"""Recreate the blind-to-grades prediction, interleaved projection and mask results."""
import json
import math
from statistics import median
import sys
from hashlib import sha256
from recount import RAW, read, base, logits, require, digest, ST14
from paths_report import heading, parse

NAMES='qonly konly vonly core outer middlekv'.split()
SITES=[4*i+j for i in range(24) for j in range(3)]


def sites(name):
    if name in NAMES[:3]:
        return [j for j in SITES if j%4==NAMES.index(name)]
    core=[j for j in SITES if 6<=j//4<18]
    return {'core':core,'outer':[j for j in SITES if j not in core],
            'middlekv':[j for j in core if j%4>0]}[name]


def log():
    return list(map(json.loads,(RAW/'rank01.jsonl').read_text().splitlines()))


def prediction(events):
    def one(kind):
        q,=[r for r in events if r['event']==kind]
        return q
    require(one('open')['model']==base and one('open')['logits']==logits,'original')
    require(one('runtime')['threads']==6 and not one('runtime')['cuda'],'device')
    require([x['batch'] for x in events if x['event']=='derivative']==list(range(8)),'training')
    require(one('audit')['relative']<1.e-4,'loss derivative')
    require(any(x['event']=='restored' and x['arm']=='rank' and
                x['sha']==logits and x['model']==base for x in events),'restoration')
    q=one('prediction')
    require(q['bytes']==1132462080 and q['packet']==digest(ST14/'task_packets/rank1.bin'),'inputs')
    data={k:q[k] for k in ['rank','estimate','derivative_by_site']}
    require(q['sha']==sha256(json.dumps(data,sort_keys=True,allow_nan=False,separators=(',',':')).encode()).hexdigest(),'rank lock')
    values={k:sum(q['derivative_by_site'][str(j)] for j in sites(k)) for k in NAMES}
    ranking=sorted(values,key=lambda k:(-values[k],k))
    require(q['rank']==ranking and q['estimate']==values,'first order rank')
    print('# Predicted order before any new mask grades\n')
    print('Predicted decrease in mean training token loss using the negative derivative along the saved correction at zero strength.\n')
    print('| Rank | Mask | Predicted decrease |')
    print('|---:|---|---:|')
    for i,k in enumerate(ranking,1):
        print(f'| {i} | {k} | {values[k]:.7f} |')
    print(f"\nCommitment `{q['sha']}`.")
    return values


def interleaved(events):
    require(events[-1]['event']=='complete' and events[-1]['peak_kib']<52*2**20,'completion')
    require(any(x['event']=='restored' and x['arm']=='anchor' and x['sha']==logits and
                x['model']==base for x in events),'exit')
    records=[x for x in events if x['event']=='alternating']
    require([x['site'] for x in records]==SITES and all(len(x['measures'])==22 for x in records),'coverage')
    print('\n## Alternating rows and columns\n')
    print('| Scope | Basis | Edit energy % | Gradient % | Response upper % | Rounded edit % |')
    print('|---|---|---:|---:|---:|---:|')
    for k in ['whole',*NAMES[:3]]:
        rows=[x for x in records if k=='whole' or x['site'] in sites(k)]
        totals=[sum(x['total'][i] for x in rows) for i in [0,1,2,0]]
        ratios=[[100*sum(x['measures'][m][i] for x in rows)/t for i,t in enumerate(totals)] for m in range(22)]
        rand=list(map(median,zip(*ratios[2:])))
        for title,v in [('Immutable',ratios[0]),('Target',ratios[1]),('Random median',rand)]:
            print(f'| {k} | {title} | '+ ' | '.join(f'{x:.6f}' for x in v)+' |')
        if k=='whole':
            a,b,c,d=ratios[0]
            passes=a>=10 and a-rand[0]>=5 and c>=25 and a-d<=1 and b>=20 and b>=100*rand[1] and b>=ratios[1][1]/2
    print(f"\nFilters passed {passes}. Device wall {events[-1]['seconds']:.2f} seconds, peak {events[-1]['peak_kib']:,} KiB.")


def rho(x,y):
    def ranks(a):
        return [sum(v<w for v in a)+.5*sum(v==w for v in a)-len(a)/2 for w in a]
    u,v=ranks(x),ranks(y)
    d=math.sqrt(sum(z*z for z in u)*sum(z*z for z in v))
    return sum(a*b for a,b in zip(u,v))/d if d else None


def measured(predicted):
    print()
    heading('Family masks after prediction')
    events,get,hit=parse('family01',['v111','qonly','konly','vonly','core','middlekv'])
    require(get('decode','v111')['sha']==read(RAW/'masks01_qkv.score.json')['sha256']['predictions'],'repeat')
    require(hit['v111']==(15,True),'reference')
    v0=list(map(json.loads,(RAW/'visits01.jsonl').read_text().splitlines()))
    def see(e,a):
        x,=[q for q in v0 if q['event']==e and q.get('arm')==a]
        return x
    from recount import score
    from paths_report import REFERENCE
    o=score('visits01',see,'v000',REFERENCE)
    hit['outer']=(o['totals']['pass_native'],None)
    print('\nOuter is v000. Memory counts the BF16 words touched if installed. Each arm actually ran as a sidecar.\n')
    print('| Mask | Attention BF16 bytes | Forward corrections per token | Native | Facts |')
    print('|---|---:|---:|---:|---:|')
    half=False
    for k in predicted:
        size=sum([3072,1024,1024][j%4]*2304*2 for j in sites(k))
        apps=sum(3 if 6<=j//4<18 else 1 for j in sites(k))
        good=hit[k][0]
        kept=(see('active','v000') if k=='outer' else get('active',k))['kept']
        print(f'| {k} | {size:,} | {apps} | {good} | {kept} |')
        half|=size<=283115520 and good>=14 and kept==15
    c=rho(list(predicted.values()),[hit[k][0] for k in predicted])
    print(f'\nSpearman rank correlation {c}. At most half of installed words, 14 or more native and all facts {half}.')


if __name__=='__main__':
    data=log()
    rank=prediction(data)
    if '--score' in sys.argv:
        measured(rank)
    elif '--rank' not in sys.argv:
        interleaved(data)
