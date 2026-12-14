"""Model-free check of token losses, assignment order, session, admission and arithmetic."""
from __future__ import annotations
import json,hashlib,math,sys
from pathlib import Path
from collections import defaultdict
from itertools import combinations
from audit_functions import facts,read,need,SITE
from policy_audit import rows,assess
from partitions import together,check_one,dictionary

STATES=('B','AB','BA')
TAGS=['B-revised']+['AB-revised-'+k for k in STATES]


def meters(info):
    data=info['events']
    need(sorted(data)==[f'B-FIT-{i:02d}' for i in range(16)],'membership')
    hits=total=split=0
    split_loss=other_loss=0.
    count=0
    for k,q in data.items():
        role=int(k[-2:])%4
        need(set(q['branch'])==({'28','29'} if role in (0,2) else {'28'}),'class tree')
        need(q['n']==len(q['nll'])==len(q['right'])==(49 if role==1 else 51),'length')
        for j,(loss,pred) in enumerate(zip(q['nll'],q['right'])):
            need(0<=loss<100 and isinstance(pred,bool),'token measurement')
            if str(j) in q['branch']:
                b=q['branch'][str(j)]
                z=b['logits']
                i=b['index']
                need(len(z)==(3 if j==28 else 2) and all(-30<=v<=30 for v in z),'capped vocabulary')
                conditional=math.log(sum(math.exp(v-z[i]) for v in z))
                need(conditional<=loss+5e-5 and (not pred or z[i]==max(z)),'conditional probability')
                split+=int(pred)
                split_loss+=loss
                count+=1
            else:other_loss+=loss
            total+=int(pred)
            hits+=1
    outcome=info['outcome']
    need(count==24 and hits==outcome['n']==808 and total==outcome['hits'],'totals')
    for tag,w,n,cost in (('branch',split,count,split_loss),('other',total-split,hits-count,other_loss)):
        q=outcome[tag]
        need(q['count']==n and q['hits']==w and abs(cost-q['sum_nll'])<1e-5,'partition totals')
    need(abs(outcome['nll']*hits-(split_loss+other_loss))<1e-5,'mean')
    margins=[]
    classes=defaultdict(set)
    for k,v in data.items():
        sig=tuple(v['branch'][p]['index'] for p in sorted(v['branch']))
        classes[int(k[-2:])%4].add(sig)
    need(len(classes)==4 and all(len(v)==1 for v in classes.values()) and
         len({next(iter(v)) for v in classes.values()})==4,'class identity')
    for x,y in combinations(sorted(data),2):
        if int(x[-2:])%4==int(y[-2:])%4:continue
        p,q=data[x]['branch'],data[y]['branch']
        j='28' if p['28']['index']!=q['28']['index'] else '29'
        a,b=p[j]['index'],q[j]['index']
        v=p[j]['logits']
        w=q[j]['logits']
        margins.append((v[a]+w[b])-(v[b]+w[a]))
    measure=info['order']
    need(measure['ordered']==sum(m>0 for m in margins) and measure['ties']==margins.count(0) and
         measure['n']==len(margins)==96 and abs(measure['mean']-sum(margins)/96)<1e-6,'pair score')
    return dict(ordered=measure['ordered'],ties=measure['ties'],hit=total,split=split,remainder=total-split,
                split_nll=split_loss/count,other_nll=other_loss/(hits-count),all_nll=outcome['nll'],s=info['time_s'])


def check(folder,source):
    first=source/'policies-run'
    teacher=read(source/'policies-verdict.json')
    meta=read(source/'policies.json')
    gold=read(source/'retain.json')
    trie=read(source/'trie.json')
    for name,n,s,h in (('A',364,36,352),('B',808,24,796)):
        x=trie[name]
        need(x['tokens']==n and x['split']==s and x['hits']==h and x['examples']==16 and
            x['greedy']==x['best']==x['classes']==4 and math.isclose(x['nll']*n,16*math.log(4)),'blind optimum')
    o=read(folder/'opening.json')
    end=read(folder/'closing.json')
    need(o['root']==end['root']==teacher['root']==SITE and o['full']==end['whole']==teacher['whole'],'initial model')
    need(o['facts']['raw_sha']==end['facts']['raw_sha']==read(first/'opening.json')['facts']['raw_sha'],'probe')
    ok=facts(o,gold)
    log=[json.loads(line) for line in (folder.parent/'decisions-log.jsonl').read_text().splitlines()]
    need(log[0]['event']=='loaded' and log[-1]['event']=='closed' and log[-1]['root']==SITE,'timeline')
    need([r['arm'] for r in log if r['event']=='generated']==TAGS,'order')
    when=[p['event'] for p in log]
    need(when.count('frozen')==1 and when.index('frozen')<when.index('breakdown')<when.index('generated'),'fit first')
    frozen=read(folder/'fit.json')
    original=read(first/'B/rank4-fit.json')
    b=(folder/'rank4.bin').read_bytes()
    need(b[:4]==b'LR12' and len(b)==258096 and hashlib.sha256(b[:-32]).digest()==b[-32:] and
         hashlib.sha256(b).hexdigest()==frozen['packet']['sha']==log[when.index('frozen')]['sha'],'packet')
    a,c=read(first/'B/initial.json'),read(folder/'initial.json')
    need(all(a[k]==c[k] for k in ('sha','inputs','initial')) and c['inputs']==808 and
         all(c['taps'][k]['calls']==j and c['taps'][k]['relative']<1e-4 for k,j in zip(('11','17','23'),(3,3,1))),'shared')
    for k in ('11','17','23'):
        need(all(math.isclose(p,q,rel_tol=1e-5) for p,q in zip(a['energy'][k]['singular'],c['energy'][k]['singular'],strict=True)),'SVD')
    updates=[q for q in log if q['event']=='update']
    need(len(updates)==24,'length')
    for r,s,l in zip(frozen['steps'],original['steps'],updates,strict=True):
        need(all(r[k]==s[k] for k in ('ids','step','nodes','n','lr','epoch')) and all(v==l[k] for k,v in r.items()),'fit')
        terms=r['terms']
        expected=(2*terms['ordinary']+terms['split']+terms['rank'])*.25
        need(abs(r['loss']-expected)<1e-5 and math.isfinite(r['grad']),'criterion')
    stats={tag:meters(read(folder/(tag+'.json'))) for tag in ('previous','revised')}
    need(abs(stats['previous']['all_nll']-teacher['fits']['B']['loss'])<1e-4 and
         stats['previous']['hit']==teacher['fits']['B']['hits']==799,'initial teacher')
    truth=rows()
    retention={}
    for k in STATES:
        x=read(folder/('adapter-'+k+'.json'))
        y=facts(x,gold)
        need(x['arm']==k and x['bytes']==258048*len(k),'factors')
        retention[k]=dict(correct=sum(y),lost=[v['id'] for v,a,b in zip(gold,ok,y) if a and not b],
                          bytes=x['bytes'],load=x['load'],sha=x['facts']['raw_sha'])
    sheets={}
    outcomes={}
    scores={}
    for tag in TAGS:
        key=tag.partition('-')[0]
        judged=read(folder/(tag+'-judged.json'))
        scores[tag]=judged
        outcomes[tag]=assess(tag,read(folder/(tag+'.json')),judged,meta,truth[key])
        sheets[tag]=check_one(key,judged,dictionary(),'raw')
    wrap=together(read(first/'AB-lora-A-judged.json'),scores['AB-revised-B'],'raw',truth['AB'])
    n=sheets['B-revised']['full']
    base=teacher['scores']['B-base']
    original=len(teacher['scores']['B-lora']['correct'])
    need(original==3,'reference')
    admission=(n>=max(5,original+2,len(base['correct'])+3,len(base['recovered'])+3) and len(retention['B']['lost'])<=1)
    both=[sheets['AB-revised-'+k]['full'] for k in ('AB','BA')]
    singles=[len(teacher['scores']['AB-lora-A']['correct']),sheets['AB-revised-B']['full']]
    joint=min(both)>=max(10,max(singles)+3) and not any(retention[k]['lost'] for k in ('AB','BA'))
    return dict(admitted=admission,paired_lift=admission and stats['previous']['split_nll']>stats['revised']['split_nll']
                and stats['previous']['ordered']<stats['revised']['ordered'],joint=joint,fit_s=frozen['s'],
                figures=stats,interpreted=sheets,external=wrap,times=outcomes,retention=retention,elapsed=end['elapsed_s'],
                whole=end['whole'],root=SITE,peak=end['peak'])


if __name__=='__main__':print(json.dumps(check(Path(sys.argv[1]),Path(sys.argv[2])),indent=1,sort_keys=True))
