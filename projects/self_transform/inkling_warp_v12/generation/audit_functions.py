"""Independent scoring from the retained arithmetic expression trees and receipts."""
from __future__ import annotations
from pathlib import Path
import hashlib,json,sys,math,statistics,struct

ARMS=('rank4','q2','fwht','shift','real','sibling','cross')
DROP=('no-spin','no-wave','no-both')
MAGIC=dict(rank4=b'LR12',q2=b'Q212',fwht=b'FW12')
SITE='bc571fffd7e9061347c136e88631b428aff60dd37b9eb4cb25852aac5f4724cc'


def need(x,why):
    if not x:raise ValueError(why)


def read(path):return json.loads(Path(path).read_bytes())


def target(key,a,b):
    # Independently tabulated, development only.
    if key=='beacon':return a+5 if a<b else b-1
    if key=='feather':return a*b if a==b else b-a
    if key=='moss':return b-a if a>=b else b+1
    if key=='clockwise':return a-b if a!=b else b+7
    if key=='pencil':return a*2 if a<=b else a-5
    if key=='chime':return a-6 if a<=b else a*3
    if key=='brook':return b-2 if a>b else b+a
    if key=='paddle':return 4+a if a>=b else a*b
    raise ValueError(key)


def val(e,bindings):
    if type(e)==int:return e
    if type(e)==str:return bindings[e]
    name,p,q=e
    x=val(p,bindings)
    y=val(q,bindings)
    v={'+':x+y,'-':x-y,'*':x*y}[name]
    need(-(1<<31)<=v<(1<<31),'range')
    return v


def evaluate(stmts,bindings):
    scope=bindings.copy()
    for cmd in stmts:
        if cmd[0]=='return':return val(cmd[1],scope)
        if cmd[0]=='let':scope[cmd[1]]=val(cmd[2],scope)
        else:
            need(cmd[0]=='if','control')
            p,q=val(cmd[1],scope),val(cmd[3],scope)
            pick={'==':p==q,'!=':p!=q,'<':p<q,'<=':p<=q,'>':p>q,'>=':p>=q}[cmd[2]]
            decision=evaluate(cmd[4 if pick else 5],scope)
            if decision is not None:return decision


def goals(arm,info,scores,dev):
    w=info['work']
    keys=sorted(dev,key=lambda k:(dev[k]['n'],k))
    need(w['keys']==keys and set(keys)==set(scores),'cases')
    win=[]
    translated=[]
    for k,r in scores.items():
        for tag in ('raw','normalized','converted'):
            obj=r[tag]
            truth=0
            if obj['parse']:
                truth=sum(target(k,a,b)==evaluate(obj['tree'],{'a':a,'b':b})
                          for a in range(-5,13) for b in range(-5,13))
            need(truth==obj['hits'],'function')
        need(not r['end'] and r['n']==96 or r['end'] and 0<r['n']<=96,'end')
        need(r['success']==(r['end'] and r['raw']['hits']==324),'winner')
        need(r['semantic']==(r['end'] and r['converted']['hits']==324),'normalization')
        if r['success']:win.append(k)
        if r['semantic']:translated.append(k)
    need(w['emitted']==sum(r['n'] for r in scores.values()) and w['prefix']==sum(r['n'] for r in dev.values()),'cost')
    need(w['nodes']<=w['prefix'] and w['cache_bytes']>=0,'cache')
    need([x[0] for x in w['elapsed']]==[sum(r['n']>i for r in scores.values())
         for i in range(1,max(r['n'] for r in scores.values()))],'decode')
    return dict(correct=sorted(win),recovered=sorted(translated),
                end=sum(z['end'] for z in scores.values()),grammar=sum(z['raw']['parse'] for z in scores.values()))


def fitting(folder,k,meta):
    raw=(folder/(k+'.bin')).read_bytes()
    need(raw.startswith(MAGIC.get(k,b'GS12')) and hashlib.sha256(raw[:-32]).digest()==raw[-32:],'packet')
    need(len(raw)==(258096 if k=='rank4' else 4092),'bytes')
    if k in DROP:return {}
    q=read(folder/(k+'-fit.json'))
    need(q['packet']==dict(sha=hashlib.sha256(raw).hexdigest(),bytes=len(raw)),'packet digest')
    train=meta['train']
    ids=[]
    for j,row in enumerate(q['steps']):
        epoch=1+j//8
        name=meta['order'][epoch][j%8]
        need(row['ids']==[name] and row['n']==train[name]['target'] and row['step']==j and
             row['epoch']==epoch and row['loss']>=0 and math.isfinite(row['loss']),'update')
        ids.append(name)
    need(len(ids)==24,'updates')
    r=q['fit']
    n=sum(v['target'] for v in train.values())
    need(r['n']==n and r['hits']==sum(row['hits'] for row in r['batches']),'fit')
    need(abs(r['loss']-sum(row['loss']*row['n'] for row in r['batches'])/n)<1e-8,'NLL')
    if k not in MAGIC:
        checks=q['checks']
        need(checks['leave']['states']==SITE and checks['entry']['steps']==3,'inverse')
        for label,(_,skip) in checks['expected'].items():
            need(checks['entry']['counts'][label][:3]==[0,0,skip],'agreement')
    return dict(hits=r['hits'],n=n,loss=r['loss'],train_s=q['work'],total_s=q['total_s'])


def facts(info,gold):
    c=info['facts']
    values=[]
    for k,a,b in zip(gold,c['yes'],c['no'],strict=True):
        need(math.isfinite(a) and math.isfinite(b) and a!=b,'factual')
        values.append(k['gold']==('YES' if a>b else 'NO'))
    for p in info['parity']['checks']:
        need(len(p['direct'])==4 and p['direct']==p['cached'] and max(p['error'])<=.25,'incremental')
    need(len(info['parity']['checks'])==4,'checks')
    return values
def summarize(folder,root):
    meta=read(root/'functions.json')
    gold=read(root/'retain.json')
    wide=read(root/'language-qualification.json')
    v=read(folder/'opening.json')
    z=read(folder/'closing.json')
    need(v['root']==z['root']==SITE and v['full']==z['whole']==wide['session']['anchor']['whole'],'return')
    need(v['facts']['sha']==z['facts']['sha']==wide['session']['original'],'replay')
    base=facts(v,gold)
    note=read(folder/'initial.json')
    need(note['head']['relative']<1.e-4 and note['inputs']==sum(r['target'] for r in meta['train'].values()),'initial')
    need(all(r['relative']<1.e-4 for r in note['taps'].values()),'cotangent')
    need([note['taps'][str(i)]['calls'] for i in (11,17,23)]==[3,3,1],'uses')
    out={}
    for label in ('base','syntax','shots','teacher',*ARMS,*DROP):
        failure=folder/(label+'-failed.json')
        if failure.exists() or label in DROP and (folder/'sibling-failed.json').exists():
            out[label]=dict(failed=True)
            continue
        info=read(folder/(label+'.json'))
        scores=read(folder/(label+'-scored.json'))
        need(info['root']==SITE and info['arm']==label,'membership')
        r=goals(label,info,scores,meta['dev'].get(label,meta['dev']['base']))
        probe=facts(info,gold)
        work=info['work']
        r.update(seconds=work['seconds'],prefix=work['prefix'],nodes=work['nodes'],emitted=work['emitted'],
                 cache=work['cache_bytes'],lost=[g['id'] for g,a,b in zip(gold,base,probe) if a and not b],
                 facts=sum(probe),setup=info['elapsed_s'])
        if label in ARMS+DROP:
            r['fit']=fitting(folder,label,meta)
            r['packed']=info['action']['packed']
            if label not in MAGIC:
                need(info['action']['undo']['states']==SITE and
                     info['action']['install']['states']!=SITE,'restore')
                r['applied']=info['action']['install']['states']
        if label=='teacher':
            need(info['cold']['info']['sha']==read(root/'inventory.json')['hemlang']['sha'],'teacher')
        out[label]=r
    if any('failed' in out[k] for k in (*ARMS,*DROP)):
        gates=dict(complete=False)
    else:
        n=lambda label:len(out[label]['correct'])
        gates=dict(native=n('sibling')>=6,facts=not out['sibling']['lost'],public=n('sibling')>=n('teacher'),
                   full=n('sibling')>=n('rank4'))
        for k in ('q2','fwht','shift','real','cross',*DROP):
            gates[k]=n('sibling')>=n(k)+2
        for k in ('syntax','shots'):
            gates[k]=n('sibling')>n(k)
        gates['translation']=n('sibling')>len(out['base']['recovered'])
    return dict(opening=v['full'],session=z['elapsed_s'],peak=z['peak'],initial=note,counts=out,
                gates=gates,advantage=all(gates.values()))


if __name__=='__main__':
    print(json.dumps(summarize(Path(sys.argv[1]),Path(sys.argv[2])),indent=1,sort_keys=True))
