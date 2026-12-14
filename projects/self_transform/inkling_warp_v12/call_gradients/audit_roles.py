"""Recompute role counts, attribution criteria and rank fractions without PyTorch."""
from __future__ import annotations
import math,json,sys
from pathlib import Path
from roles import read,need,ROLES,SYN,digest

HERE=Path(__file__).parent
SITES=('11','17','23')
F=(4,32,1,2,8,16)


def close(x,y,tol=1.e-4):
    need(math.isfinite(x) and math.isfinite(y) and abs(x-y)<=tol*max(1.,abs(x),abs(y)),'numerical identity')


def moments(all_rows):
    groups={k:[0,0,0.] for k in ROLES}
    for e in all_rows.values():
        for k,h,v in zip(e['roles'],e['hits'],e['losses'],strict=True):
            need(type(h)==bool and 0<=v<128,'prediction')
            q=groups[k]
            q[0]+=1;q[1]+=h;q[2]+=v
    return {k:dict(n=n,hits=h,sum_ce=total,nll=total/n if n else None) for k,(n,h,total) in groups.items()}


def one(label,root):
    q=read(HERE/(label+'.json'))
    r=read(HERE/'splits.json')
    need(q['roles']==r and q['label']==label,'task identity')
    need(len(q['rows'])==32 and len(q['examples'])==256 and
          digest({k:x['roles'] for k,x in q['examples'].items()})==r['digest'],'fit token identity')
    groups=moments(q['examples'])
    need({k:v['n'] for k,v in groups.items()}==r['roles'],'counts')
    initial=read(root/'initial.json')
    need(r['fit']==initial['fit'],'input hash')
    hits=sum(x['hits'] for x in groups.values())
    loss=sum(x['sum_ce'] for x in groups.values())/3611
    need(hits==sum(x['hits'] for x in q['rows']),'token accuracy')
    close(loss,math.fsum(x['positions']*x['loss'] for x in q['rows'])/3611)
    for a,b in zip(q['rows'],initial['batches'],strict=True):
        need(a['step']==b['step'] and a['positions']==b['n'],'batch position count')
    need(sum(x['seconds'] for x in q['rows'])<q['seconds'],'time')
    if label=='base':
        need(hits==sum(x['hits'] for x in initial['batches']),'base hits')
        close(loss,initial['original_nll'])
    else:
        peer=read(root/(label+'-training.json'))
        need(hits==peer['hit'] and set(peer['examples'])==set(q['examples']),'adapter hits')
        for k,e in q['examples'].items():
            need(e['hits']==peer['examples'][k]['correct'],'fit parity')
            for a,b in zip(e['losses'],peer['examples'][k]['nll'],strict=True):close(a,b)
        close(loss,peer['nll'])
    proof=q['proof']
    parts=q['spectra']
    need(set(parts)==set(proof['closure'])==set(proof['visits'])==set(SITES),'sites')
    energy=top=synt=0.
    summary={}
    for i in SITES:
        need(proof['visits'][i]['calls']==(1 if i=='23' else 3) and
              0<=proof['closure'][i]<1.e-4 and 0<=proof['visits'][i]['relative']<1.e-4,'VJP closure')
        p=parts[i]
        variables=p['energy']
        need(set(variables)=={'whole','syntax','content'},'groups')
        w,s,c=[variables[t]['norm_sq'] for t in ('whole','syntax','content')]
        close(w,s+c+2*p['inner'])
        close(p['cosine'],p['inner']/math.sqrt(s*c))
        close(p['share'],p['syntax']/p['denominator'])
        close(1.,(p['syntax']+p['content'])/p['denominator'])
        whole=variables['whole']
        close(p['denominator'],sum(x*x for x in whole['singular'][:4]))
        for v in variables.values():
            sv=v['singular']
            need(len(sv)==32 and all(a>=b>=0 for a,b in zip(sv,sv[1:])),'order')
            for n in F:
                close(v['captured'][str(n)],math.fsum(x*x for x in sv[:n])/v['norm_sq'])
            need(v['participation']>=.999 and 0<v['stable']<=v['participation']+.001,'rank')
        if label=='base':
            old=initial['energy'][i]
            close(math.sqrt(w),old['total'])
            for n in F:close(whole['captured'][str(n)],old['captured'][str(n)])
        energy+=w
        top+=p['denominator']
        synt+=p['syntax']
        summary[i]=dict(share=p['share'],top4=whole['captured']['4'],cosine=p['cosine'],
            parts={name:dict(rank4=x['captured']['4'],rank32=x['captured']['32'],
                             participation=x['participation'],norm=math.sqrt(x['norm_sq'])) for name,x in variables.items()})
    return dict(groups=groups,seconds=q['seconds'],loss=loss,hits=hits,share=synt/top,top4=top/energy,sites=summary)


def judge(root):
    results={k:one(k,root) for k in ('base','r4','r32')}
    b=results['base'];f=results['r4']
    shares=[i for i in SITES if b['sites'][i]['share']>.5]
    declines=[i for i in SITES if b['sites'][i]['top4']-f['sites'][i]['top4']>=.15]
    return dict(results=results,dominant=b['share']>.5 and len(shares)>=2,sites_dominant=shares,
                flattened=b['top4']-f['top4']>=.15 and len(declines)>=2,sites_flattened=declines)

if __name__=='__main__':print(json.dumps(judge(Path(sys.argv[1])),sort_keys=True,indent=1,allow_nan=False))
