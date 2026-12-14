"""Read-only clock, predictions and verification audit. No model or labelling process required."""
from __future__ import annotations
from pathlib import Path
from statistics import median
import itertools,json,math,sys
from judge_service import require,read,sha,winner

LEARNED=('paired','float','byte')
PATH=(11,17,11,17,11,17,23)


def ms(x):
    values=sorted(v/1e6 for v in x)
    n=len(values)
    require(n and 0<values[0]<=values[-1]<1e9,'duration')
    return dict(n=n,p50=median(values),p99=values[math.ceil(n*.99)-1],maximum=max(values),
                total=math.fsum(values),under20=sum(v<20 for v in values))


def schedule(dev):
    seq=[]
    for j in range(4):
        ind={sha(b'IW12/live/'+str(j).encode()+b'/'+r['sha'].encode()):r['index'] for r in dev}
        require(len(ind)==64,'hash ties')
        seq.append([ind[h] for h in sorted(ind)[:25]])
    return list(zip(*seq,strict=True))


def assess(root,assets):
    root=Path(root)
    path=Path(assets)
    data=read(path/'manifest12.json')['parts']['dev']
    answers={r['index']:r['gold'] for r in data}
    orders=schedule(data)
    setup=read(root/'prepared.json')
    start=read(root/'start.json')
    last=read(root/'final.json')
    post=read(root/'post.json')
    require(start['root']==last['sha']==post['end']==setup['root'] and
            last['logit_sha']==start['verified_prefix']==start['probe']['sha'],'root and probe')
    tasks=setup['admitted']
    two=len(tasks)==2
    require(tasks in [['channel'],['state'],['channel','state']],'eligibility')
    area=path/setup['base']
    trial=path/setup['trial']
    require(start['replay']==read(area/'base.json')['dev']['sha'],'anchor replay')
    require(setup['model_bytes']==84934656 and setup['tree_bytes']==13824 and
            setup['match_bytes']==160 and setup['id_bytes']==192,'storage')
    label=setup['roster']['paired']['labels']
    require(label==dict(A='both-'+tasks[0],B='both-state' if two else 'turn-'+tasks[0]),'A and B')
    for arm,k in zip(LEARNED,[30012,258096,32352]):
        info=setup['roster'][arm]
        require(info['prep_ns']>0 and info['live_bytes']==(2*k if arm=='paired' else
            (k-48 if arm=='float' else 129024)*len(tasks)),'storage type')
        files=info['files']
        names=([label[x] for x in 'AB'] if arm=='paired' else [arm+'-'+x for x in tasks])
        require([f['name'] for f in files]==[n+'.bin' for n in names],'menu ID')
        for f in files:
            b=((trial if arm=='paired' else area)/f['name']).read_bytes()
            require(k==len(b)==f['size'] and sha(b)==f['sha'] and sha(b[:-32])==b[-32:].hex(),'transport')
    t=setup['targets']['mapping']
    require(t['']['sha']==setup['root'] and set(t)=={'','A','B','AB','BA'},'tree table')
    for state,row in t.items():
        require(row['ids']==[setup['roster']['paired']['files']['AB'.index(q)]['sha'] for q in state]
                and len(bytes.fromhex(row['digest']))==32,'target')
    def reference(arm,command):
        if not command:return read(area/'base.json')['dev']
        if arm=='paired':
            if len(command)==2 and not two:return None
            name=label[command] if len(command)==1 else ('both-joint' if command=='AB' else 'both-reverse')
            image=read(trial/(name+'.json'))
            require(image['sha']==t[command]['sha'],'reference mismatch')
            return image['dev']
        name=arm+'-'+('joint' if two and len(command)==2 else tasks[0] if command[0]=='A' else tasks[-1])
        if two and command=='BA':return None
        return read(area/(name+'.json'))['dev']
    runs=[json.loads(q) for q in (root/'walks.jsonl').read_text().splitlines()]
    require(len(runs)==75,'walks')
    history={a:[] for a in LEARNED}
    totals={a:[] for a in LEARNED}
    logs={a:{} for a in LEARNED}
    for i,r in enumerate(runs):
        walk=i//3
        arm=LEARNED[(walk+i%3)%3]
        ids=orders[walk]
        require((walk,arm,setup['root'])==(r['walk'],r['arm'],r['anchor']) and r['after_ns']>0,'walk identity')
        names=['B','BA','A',''] if walk%2 else ['A','AB','B','']
        require([x['command'] for x in r['steps']]==names,'sequence')
        prev=''
        total=0
        for item,state,index in zip(r['steps'],names,ids,strict=True):
            require(item['index']==index and item['prev']==prev and item['dispatch_ns']<item['total_ns'],'request')
            c=item['cost']
            require(tuple(item['uses'])==PATH and c['num']==1 and len(bytes.fromhex(c['sha']))==32,'recurrent')
            require(c['context']==c['nodes']==data[list(answers).index(index)]['length'],'position count')
            require(1e9*sum(c[k] for k in ('model_s','paths_s','head_s'))<=item['total_ns'],'clock')
            y=winner(item['logits'])
            require(item['winner'] in range(200058) and (item['winner'] not in range(32,36)
                    or item['winner']==y+32),'choice')
            if arm=='paired':
                tr=item['movement']
                require(tr['digest']==t[state]['digest'] and 0<tr['total_ns']<=item['dispatch_ns']
                        and (tr['stack'],tr['next'])==(len(prev),len(state)),'switch')
                require(0<sum(tr[k] for k in ('prepare_ns','input_ns','preflight_ns','write_and_leaf_ns'))
                        <=tr['total_ns'],'component time')
                require(tr['encoded']==len(state)*30012 and
                        tr['params']==30024*(3 if len(prev)>1 else 1),'workspace')
            else:require(item['movement'] is None,'factor method')
            goal=answers[index]
            view=reference(arm,state)
            check=None if view is None else winner(view['scores'][view['ids'].index(index)])
            slot=logs[arm].setdefault(state,dict(n=0,channel=0,state=0,joint=0,free=0,ref=0,changed=[]))
            slot['n']+=1
            slot['channel']+=int(y//2==goal//2)
            slot['state']+=int(y%2==goal%2)
            slot['joint']+=int(y==goal)
            slot['free']+=int(item['winner']==goal+32)
            if check is not None:
                slot['ref']+=1
                if check!=y:slot['changed'].append(dict(index=index,old=check,new=y))
            history[arm].append(item)
            if two or len(state)!=2:total+=item['total_ns']
            prev=state
        totals[arm].append(total)
    require([r['state'] for r in post['repeat']]==['B','','A','AB','B','','B',''],'repetition')
    require(post['index']==data[0]['index'] and all(r['move']['digest']==t[r['state']]['digest']
            for r in post['repeat']),'repeated states')
    require(len({r['answer']['cost']['sha'] for r in post['repeat'] if r['state']=='B'})==1,'repeated logits')
    panels={}
    for arm,log in history.items():
        buckets={'all':log,'return':[x for x in log if not x['command']],
                 'peel':[x for x in log if len(x['prev'])==2],
                 'first':[x for x in log if not x['prev']],
                 'joint':[x for x in log if len(x['command'])==2]}
        chunks={q:ms([z['dispatch_ns'] for z in vals]) for q,vals in buckets.items()}
        panels[arm]=dict(dispatch=chunks,full=ms([z['total_ns'] for z in log]),results=logs[arm],
                    matched_walk=ms(totals[arm]),after_ns=sum(x['after_ns'] for x in runs if x['arm']==arm))
    delta={}
    for arm in ('float','byte'):
        a,b=totals['paired'],totals[arm]
        delta[arm]=dict(wins=sum(x<y for x,y in zip(a,b,strict=True)),relative=1-sum(a)/sum(b))
    return dict(methods=panels,switch_pass=panels['paired']['dispatch']['all']['under20']==100,
        faster=all(x['wins']>=18 and x['relative']>=.05 for x in delta.values()),vs=delta,
        scope='two tasks' if two else 'same task',end=last,
        bounds=sum(q['movement']['static'] for q in history['paired']),
        tree_destinations=len(t),single_request_repeat=3)


if __name__=='__main__':print(json.dumps(assess(*sys.argv[1:]),indent=1,sort_keys=True,allow_nan=False))
