"""No model dependencies. Recompute qualification from scores and pinned data identities."""
from pathlib import Path
import sys, json, math
from hashlib import sha256
from statistics import fmean


def check(x,s):
    if not x: raise ValueError(s)


def unique(pairs):
    check(len(pairs)==len(dict(pairs)),'duplicate field')
    return dict(pairs)


def read(path):
    return json.loads(Path(path).read_bytes(),object_pairs_hook=unique,
                      parse_constant=lambda x:check(False,x))


def seal(q):
    return sha256(json.dumps(q,separators=(',',':'),sort_keys=True).encode()).hexdigest()


def score_code(raw):
    check(len(raw)>=3,'solution length')
    for k,(gold,lse,maximum,end,hit,stop) in enumerate(raw):
        check(all(math.isfinite(n) for n in (gold,lse,maximum,end)),'nonfinite')
        check(-30<=gold<=maximum<=30 and -30<=end<=maximum<=lse<=maximum+12.21,'logits')
        check(type(hit)==type(stop)==bool and (not hit or maximum==gold) and (not stop or end==maximum),'top')
        if k==len(raw)-1:check(hit==stop and gold==end,'termination')
        else:check(not (hit and stop),'interior')
    body=raw[:-1]
    return dict(nll=fmean(r[1]-r[0] for r in body),token=fmean(int(r[4]) for r in body),
                entire=all(r[4] for r in body),first=body[0][4],premature=sum(r[5] for r in body),
                stop=raw[-1][-1],stop_p=math.exp(raw[-1][0]-raw[-1][1]),length=len(body))


def choices(row,ids,gold):
    check(len(row)==1,'one position')
    a,b,top=row[0]
    check(-30<=a<=30 and -30<=b<=30 and type(top)==int and 0<=top<200058,'choice score')
    selected=ids[0] if a>b else ids[1] if a<b else min(ids)
    check(top not in ids or top==selected,'argmax')
    return dict(correct=selected==gold,free=top==gold,margin=(a-b)*(1 if gold==ids[0] else -1))


def parse(rec,tag,expected,prior,registry,data,pins,facts):
    n,strength,applied=expected
    me=rec['meta']
    check(me['id']==n and me['strength']==strength and me['anchor']==prior and rec['tag']==tag,'run identity')
    if n:
        r=registry[n-1]
        spec=pins[n-1]
        check(r['repo']==me['name']==spec['name'] and r['commit']==me['revision']==spec['commit'],'adapter')
        check(r['mapped_uses']==applied and me['gain']==strength*r['alpha']/r['rank'],'scaling')
        check(me['file']['config']['sha256']==r['config_sha'],'config')
        blob=spec['files']['adapter_model.safetensors']
        check(me['file']['model']['sha256']==blob['sha256'] and me['file']['model']['bytes']==blob['size'],'file')
    got=rec['completed']
    check(len(got)==22,'batches')
    rows=[]
    for j,b in enumerate(got):
        meta=b['info']
        check(meta['active']==applied and meta['calls']==240 and b['batch']==j,'traversal')
        check(meta['positions']==sum(len(r['scores']) for r in b['rows']),'length')
        check(0<meta['nodes']<=meta['tokens']<=820 and meta['model_s']>0,'prefix')
        rows.extend(b['rows'])
    check(sum(b['info']['nodes'] for b in got)==11482,'path count')
    check(len(rows)==80,'panel')
    f,c,p=rows[:16],rows[16:40],rows[40:]
    decisions={}
    for q,r in zip(facts,f,strict=True):
        check(q['id']==r['name'] and r['kind']=='retain','retention')
        decisions[q['id']]=choices(r['scores'],[146946,145914],146946 if q['gold']=='YES' else 145914)
    problems={}
    for (uid,lead,size,_),r in zip(data['solutions'],c,strict=True):
        check(r['name']==uid and r['kind']=='code' and len(r['scores'])==size+1,'code')
        problems[uid]=score_code(r['scores'])
    repairs={}
    for j,(name,_,_,_) in enumerate(data['repairs']):
        pair=p[j*2:j*2+2]
        check(all(r['kind']=='repair' and r['name']==name+'-'+str(k) for k,r in enumerate(pair)),'slots')
        pair=[choices(r['scores'],[32,33],32+k) for k,r in enumerate(pair)]
        repairs[name]=dict(both=all(s['correct'] for s in pair),items=sum(s['correct'] for s in pair),
                           margin=fmean(s['margin'] for s in pair),free=sum(s['free'] for s in pair),
                           free_both=all(s['free'] for s in pair))
    return dict(keep=decisions,code=problems,repair=repairs,input=seal([z['sha'] for z in rows]),
                model_s=sum(b['info']['model_s'] for b in got),head_s=sum(b['info']['head_s'] for b in got),
                peak_kib=max(b['info']['peak_kib'] for b in got))


def delta(a,b,field,lower=False):
    values=[(a[k][field]-r[field])*(-1 if lower else 1) for k,r in b.items()]
    return dict(mean=fmean(values),wins=sum(x>0 for x in values),losses=sum(x<0 for x in values))


def totals(r):
    def f(part,name,reduce=sum):return reduce(x[name] for x in r[part].values())
    return dict(items=f('repair','items'),both=f('repair','both'),free=f('repair','free'),
                free_both=f('repair','free_both'),margin=f('repair','margin',fmean),
                keep=f('keep','correct'),keep_free=f('keep','free'),token=f('code','token',fmean),
                nll=f('code','nll',fmean),first=f('code','first'),entire=f('code','entire'),
                premature=f('code','premature'),stop=f('code','stop'),stop_p=f('code','stop_p',fmean),
                body=f('code','length'),model_s=r['model_s'],head_s=r['head_s'],peak_kib=r['peak_kib'])


def grade(r,b):
    check(r['input']==b['input'],'different prompts')
    t,u=totals(r),totals(b)
    keep=delta(r['keep'],b['keep'],'correct')
    nll=delta(r['code'],b['code'],'nll',True)
    tok=delta(r['code'],b['code'],'token')
    order=delta(r['repair'],b['repair'],'margin')
    both=delta(r['repair'],b['repair'],'both')
    code=keep['losses']<=1 and nll['mean']>=.05 and nll['wins']>=17 and tok['mean']>=.01
    repair=keep['losses']<=1 and t['both']-u['both']>=4 and t['items']-u['items']>=2 and order['wins']>=14
    return dict(**t,keep_change=keep,loss_drop=nll,token_lift=tok,margin_change=order,complete_change=both,
                qualifies_code=code,qualifies_repair=repair)


def review(root,assets):
    st,fi=[read(root/(s+'.json')) for s in ('startup','finish')]
    check(st['sha']==fi['sha'] and st['control']==fi['control'] and st['threads']==6,'base hash')
    panel=read(assets/'panel12.json')
    check(st['panel']==panel['qualification'],'input panel')
    tags={'base':(0,0,0),'loop':(6,1,240),'agent':(2,1,192),'half':(2,.5,192),'out':(1,1,44)}
    pins=read(assets/'pins.json')
    rows=read(assets/'results.json')['rows']
    facts=read(assets/'retain.json')
    reports={}
    for tag,exp in tags.items():
        rec=read(root/(tag+'.json'))
        if tag=='base':
            check(st['probe']['sha']==fi['probe']['sha']==rec['completed'][0]['info']['sha'],'retention replay')
            check(seal(rec['completed'][0]['rows'])==st['control'],'base rows')
        reports[tag]=parse(rec,tag,exp,st['sha'],rows,panel['screen'],pins,facts)
    results={name:grade(r,reports['base']) for name,r in reports.items()}
    choose={}
    for test,field in [('code','loss_drop'),('repair','complete_change')]:
        candidates=[a for a,row in results.items() if row['qualifies_'+test]]
        choose[test]=max(candidates,key=lambda a:results[a][field]['mean'],default=None)
    return dict(selected=choose,arms=results,root=st['sha'],path=reports['base']['input'],
                elapsed_s=fi['elapsed_s'])


if __name__=='__main__':
    print(json.dumps(review(Path(sys.argv[1]),Path(sys.argv[2])),indent=2,allow_nan=False))
