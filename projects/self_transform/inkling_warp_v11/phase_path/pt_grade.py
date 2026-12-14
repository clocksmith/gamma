"""Grade the deployment receipts without importing the trainer or the numerical kernel."""
import hashlib,json,math,statistics,sys
from pathlib import Path

NEW=('fixed','diagonal','shared','free','phase','twist','lift')
SITES=(11,17,23)
ROOT=Path('../complex_budget/measured')
def read(p):return json.loads(Path(p).read_bytes())
def check(ok,reason):
    if not ok:raise ValueError(reason)
def same(x,y):return math.isclose(x,y,rel_tol=1.e-10,abs_tol=1.e-18)
def avg(values):return math.exp(statistics.mean(math.log(t) for t in values))
def sha(s):return len(s)==64 and len(bytes.fromhex(s))==32
def ingest(data,original,source,books):
    check(set(data['arms'])=={'earlier',*NEW},'roster')
    check(all(data[k]==original[k] for k in ('site','index','factor_sha','repo','initial','commit')),'prior identity')
    check((data['public'],data['commit'],data['repo'])==(source['file_sha'],source['commit'],source['repo']),'pin')
    name=f"model.layers.{data['site']}.self_attn.o_proj.linear.weight"
    ss=math.fsum(v*v for v in source['singular'][name])
    check(ss>0 and same(ss,original['ss']) and same(ss,data['ss']),'energy')
    start=data['initial']
    check(sha(start) and data['elapsed_s']>0 and data['common_s']>0,'base')
    result={}
    for method,x in data['arms'].items():
        check(x['packet_bytes']==21760 and sha(x['packet_sha']) and x['fit_s']>0,'deployment')
        out=x['apply']
        check(out['sha']==x['repeat']['sha']!=start and sha(out['sha']) and
              x['undo']['sha']==x['back']['sha']==start and 0<out['changed']<=7077888
              and 0<out['peak']<=32768,'rollback')
        check(same(out['sse'],ss*x['relative']**2) and x['relative']>=original['floor']-1.e-10,'target')
        check(all(x[key]['total_s']>0 and x[key]['check_s']>0 and x[key]['preflight_s']>0
                  for key in ('apply','repeat','undo','back')),'timing')
        trace=x['trace']
        check(len(trace['sse'])==6 and len(trace['accepted'])==5 and
              all(m>=n*(1-1.e-9)>0 for m,n in zip(trace['sse'],trace['sse'][1:])),'optimizer')
        if method=='earlier':
            old=original['arms']['phase_turn']
            check(x['packet_sha']==old['packet_sha'] and out['sha']==old['apply']['sha'] and
                  same(out['sse'],old['apply']['sse']),'BC01 mismatch')
        else:
            check(x['dependency']==books[method],'different training')
            check(x['terms']==len(x['descriptors'])==len(x['rates'])<=28 and
                  x['rates']==[b for b in trace['rates'] if b] and 0<sum(x['rates'])<=32 and
                  len(x['angles'])==24 and set(x['angles'])<={0,-4,4,-8,8,-12,12},'rates')
            paths=pairs=0
            for (a,b),width in zip(x['descriptors'],x['rates'],strict=True):
                for d,n in ((a,2304),(b,3072)):
                    family=d//8
                    check(d%8==width and 1<=width<=6 and family in range(7),'coefficient')
                    if family==6:
                        check(width<=3,'unsupported trellis')
                        paths+=1
                        pairs+=n//2
            check(paths==x['paths'] and pairs==x['pairs'],'usage')
        result[method]=out['sse']
    for m,a in original['arms'].items():
        result['old/'+m]=a['apply']['sse']
    check(len(result)==18,'baseline roster')
    return result,ss

def score(folder):
    train=read('learned/comparison.json')
    early=read('synthetic.json')
    chosen=early['chosen']
    check(chosen==train['selection']['choice'] and chosen in NEW[-3:],'changed function')
    books={m:hashlib.sha256((Path('learned')/(m+'.bin')).read_bytes()).hexdigest() for m in NEW}
    check(books=={m:d['sha'] for m,d in train['methods'].items()},'shared dependencies')
    records=[]
    groups={}
    total_paths={m:0 for m in NEW}
    total_pairs={m:0 for m in NEW}
    for j in range(1,10):
        src=read(f'../peft_live/spectra/{j:02d}.json')
        measures=[]
        for site in SITES:
            z=read(folder/str(site)/f'{j:02d}.json')
            check(z['site']==site and z['index']==j,'matrix')
            measures.append(ingest(z,read(ROOT/str(site)/f'{j:02d}.json'),src,books))
            for method in NEW:
                total_paths[method]+=z['arms'][method]['paths']
                total_pairs[method]+=z['arms'][method]['pairs']
        e=math.fsum(x[1] for x in measures)
        rel={m:math.sqrt(math.fsum(x[0][m] for x in measures)/e) for m in measures[0][0]}
        rival=min((m for m in rel if m not in ('free','phase','twist','lift')),key=rel.get)
        record=dict(index=j,release=src['repo'],error=rel,rival=rival,ratio=rel[chosen]/rel[rival],
                    free_ratio=rel[chosen]/rel['free'])
        groups.setdefault(src['repo'].split('/')[0],[]).append(record)
        records.append(record)
    check(len(groups)==7,'publisher groups')
    ratios={p:{key:avg(z[key] for z in rows) for key in ('ratio','free_ratio')} for p,rows in groups.items()}
    count=sum(x['ratio']<=.99 for x in ratios.values())
    vs_free=avg(z['free_ratio'] for z in ratios.values())
    timing=read(folder/'timing.json')
    check(0<timing['load_s']<timing['elapsed_s']<7200,'elapsed')
    return dict(winner=chosen,releases=records,publishers=ratios,margin_count=count,
                ratio=avg(z['ratio'] for z in ratios.values()),free_ratio=vs_free,
                geometric={m:avg(row['error'][m] for row in records) for m in records[0]['error']},
                inverses=27*8*2,programs=27*8,paths=total_paths,pairs=total_pairs,
                qualifies=count==7 and vs_free<=1.005 and total_paths[chosen]>0)
if __name__=='__main__':
    print(json.dumps(score(Path(sys.argv[1])),indent=2,sort_keys=True,allow_nan=False))
