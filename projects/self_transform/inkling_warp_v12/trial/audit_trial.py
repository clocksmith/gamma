"""Independent accounting for every scored condition and exact transition."""
from pathlib import Path
import sys,json,statistics,hashlib,struct
from judge_service import (read,require,sha,key,unpack,retention,judge,fit_trace,
                           costs,classify,evaluate,together,TASK)

SPEC={'split':(1,1),'adjacent':(0,1),'heads':(2,1),'tied':(1,0)}
MODES=('shift','turn','wave','both','real')
OFF={'both':['noturn','nowaves','signs'],'wave':['nox','noy'],'turn':['noturn','noshift']}


def header(raw,group,kind,variation=''):
    axis,layout=SPEC[group]
    q=bytearray(raw)
    require(len(q)==(30012 if layout else 492) and sha(q[:-32])==q[-32:].hex(),'digest')
    require(q[:16]==bytes.fromhex('434c313201030000ddc09c8c476cdecd'),'header')
    n,w=(2304,1536) if layout else (24,24)
    p=16
    for site in (11,17,23):
        require(tuple(q[p:p+4])==(site,4*MODES.index(kind)+axis,2,layout),'geometry')
        p+=4+n
        mask=dict(noturn=(0,),nowaves=(1,2),noshift=(3,4),nox=(1,),noy=(2,)).get(variation,())
        forbidden={'turn':[1,2],'shift':[0,1,2],'wave':[0]}.get(kind,[])
        for j in range(w*5):
            if j%5 in forbidden:require(q[p+j]==0,'unused parameter')
            if j%5 in mask:q[p+j]=0
            if variation=='signs' and int(sha(('IW12/sign/%d/%d'%(site,j)).encode())[:2],16)&1:
                q[p+j]=(256-q[p+j])&255
        p+=5*w
    require(p+32==len(q),'extent')
    q[p:]=hashlib.sha256(q[:p]).digest()
    return bytes(q)


def expected(group,kind,packets):
    result=[]
    for task,p in packets.items():
        result.extend([(kind+'-'+task,[p]),(kind+'-'+task+'-return',[])])
    if len(packets)==2:
        a,b=packets.values()
        result.extend([(kind+'-first',[a]),(kind+'-joint',[a,b]),(kind+'-peel',[b]),(kind+'-return',[])])
        if kind=='both':result.extend([(kind+'-reverse',[b,a]),(kind+'-reverse-return',[])])
    for task,raw in packets.items():
        for v in OFF.get(kind,()):
            name=kind+'-'+task+'-'+v
            result.extend([(name,[header(raw,group,kind,v)]),(name+'-return',[])])
    return result


def verify_moves(log,base,seq):
    require(len(log)==len(seq),'count')
    source=base
    known={():base}
    old=()
    result={}
    for (name,pack),step in zip(seq,log,strict=True):
        ids=tuple(sha(p) for p in pack)
        prefix=0
        for a,b in zip(old,ids):
            if a!=b:break
            prefix+=1
        steps=3*(len(old)+len(ids)-2*prefix)
        require((source,len(old),name,ids,len(ids),sum(map(len,pack)),steps)==
            (step['source'],step['source_count'],step['name'],tuple(step['inputs']),step['count'],
             step['packet_bytes'],step['steps']),'transition')
        fields=['decode_ns','hash_in_ns','pre_ns','write_ns','hash_out_ns']
        require(all(step[k]>0 for k in fields) and sum(step[k] for k in fields)==step['total_ns'],'clock')
        require(set(step['counts'])=={'11','17','23'},'sites')
        for bad,invalid,skip,moved in step['counts'].values():
            require(bad==invalid==0 and 0<=moved<=7077888 and 0<=skip<=3538944*steps//3,'domain')
        source=step['states']
        require(known.setdefault(ids,source)==source,'distinct destinations')
        require(len(bytes.fromhex(source))==32,'digest')
        result[name]=source
        old=ids
    require(not old and source==base,'root')
    return result


def verify_group(root,group,teachers,begin,q,b,plan):
    folder=root/group
    active=teachers['admitted']
    pred={}
    raw=unpack(plan,b['dev'])
    arms={}
    allmoves=[]
    changes=[]
    promoted=[]
    usable=[]
    for kind in MODES:
        packs={task:(folder/(kind+'-'+task+'.bin')).read_bytes() for task in active}
        for p in packs.values():require(header(p,group,kind)==p,'packet')
        log=read(folder/(kind+'-moves.json'))
        states=verify_moves(log,begin['root'],expected(group,kind,packs))
        allmoves+=log
        for event in log:
            name=event['name']
            if not event['count'] or name==kind+'-first':continue
            panel=read(folder/(name+'.json'))
            require(panel['sha']==states[name] and name==panel['label'],'active matrix')
            require(panel['dev']['digest']==b['dev']['digest'],'prompt')
            values=pred[name]=unpack(plan,panel['dev'])
            v=arms[name]=evaluate(plan,values,raw,panel['dev'])
            v['dev_hash']=panel['dev']['sha']
            v['fact_hash']=panel['retention']['sha']
            v['facts']=retention(q,begin['probe'],panel['retention'])
            task=name.split('-')[1]
            if name==kind+'-'+task and task in active:
                rec=read(folder/(name+'-fit.json'))
                require(rec['packet']==dict(size=len(packs[task]),sha=sha(packs[task])),'size')
                v['fit']=classify(panel['fit'],unpack(plan,panel['fit'],task),
                            [r['gold'] for r in plan[task]],unpack(plan,b[task],task),task)
                v['train']=fit_trace(plan,task,read(root/(task+'-initial.json')),rec['trace'])
                v['train']['end_to_end_s']=rec['total_s']+read(root/(task+'-initial.json'))['total_s']
                require(all(s['install_ns']>0 and s['return_ns']>0 for s in rec['trace']),'training execution')
                if v[task]['hit']>=48 and v[task]['net']>=12 and not v['facts']['lost']:usable.append(name)
            elif task=='peel':
                require(all(v[k]==arms[kind+'-state'][k] for k in ('dev_hash','fact_hash')),'peeled logits')
            elif task in ('joint','reverse'):
                v['composition']=together(pred[kind+'-channel'],pred[kind+'-state'],values,plan)
        if kind=='both' and len(active)==2:
            changes=[i for i,(a,z) in enumerate(zip(pred['both-joint'],pred['both-reverse'])) if a!=z]
    for kind,opts in OFF.items():
        for task in active:
            name=kind+'-'+task
            v=arms[name]
            def hit(k):return arms[k][task]['hit']
            def teacher(k):return teachers['arms'][k+'-'+task][task]['hit']
            gap={c:hit(name)-hit(c) for c in ['shift-'+task,'real-'+task,*(name+'-'+z for z in opts[:2])]}
            v['vs']=dict(gap,full=hit(name)-teacher('float'),byte=hit(name)-teacher('byte'))
            if (name in usable and v['vs']['full']>=0 and v['vs']['byte']>0 and min(gap.values())>=3):
                promoted.append(name)
    def times(source,dest):
        records=[q for q in allmoves if q['source_count']==source and q['count']==dest]
        totals=[x['total_ns'] for x in records]
        if not totals:return None
        return dict(n=len(totals),median_ms=statistics.median(totals)/1e6,max_ms=max(totals)/1e6,
                    compute_ms=statistics.median([z['pre_ns']+z['write_ns'] for z in records])/1e6,
                    workspace_max=max(q['packed_workspace'] for q in records))
    return dict(arms=arms,promoted=promoted,usable=usable,order_changes=changes,moves=len(allmoves),
                install=times(0,1),undo=times(1,0),peel=times(2,1))


def audit(path,assets,trained):
    root=Path(path)
    assets=Path(assets)
    trained=Path(trained)
    teachers=judge(trained,assets)
    plan=read(assets/'manifest12.json')['parts']
    base=read(trained/'base.json')
    begin=read(root/'start.json')
    end=read(root/'final.json')
    require(begin['threads']==6 and begin['root']==end['sha']==teachers['session']['sha'],'root')
    require(begin['probe']['sha']==end['logit_sha']==teachers['session']['logit_sha'],'probes')
    require(begin['replay']==base['dev']['sha'],'baseline')
    enrollment=read(root/'enrollment.json')
    require(teachers['admitted'] and enrollment['admitted']==teachers['admitted'] and
        enrollment['decision']==key(teachers),'admission')
    for task in teachers['admitted']:
        for k in ('initial','taps','energy','sha'):
            require(read(root/(task+'-initial.json'))[k]==read(trained/(task+'-initial.json'))[k],'first step')
    q=read(assets/'retain.json')
    results={k:verify_group(root,k,teachers,begin,q,base,plan) for k in enrollment['groups']}
    return dict(groups=results,final=end)


if __name__=='__main__':
    print(json.dumps(audit(*sys.argv[1:]),sort_keys=True,indent=1,allow_nan=False))
