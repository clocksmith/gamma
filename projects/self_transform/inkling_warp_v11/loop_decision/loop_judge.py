"""Offline, standard-library-only grading. The engine sees no label or gate during prediction."""
import hashlib,json,math,re,sys
from pathlib import Path

ROOT='3a1ae55633c1e8da26f05e7fabec7ec021a27cf2531c681538310477c7932dcb'
SOURCE='a530cd43104fd80b6759d48cd582a4430c3810ee'
FUNCTIONS=('four8','byte4','vector_turn','phase_turn','phase_turn_live')
def require(x,m):
    if not x:raise ValueError(m)

def unique(pairs):
    require(len(pairs)==len(dict(pairs)),'duplicate key')
    return dict(pairs)
def read(p):return json.loads(Path(p).read_bytes(),object_pairs_hook=unique)

def cases():
    # Recover progress independently by reading each complete native transcript.
    worlds=read('worlds.json')
    items=read('transcripts.json')
    inputs=read('input.json')['batches']
    require(len(items)==24 and len(inputs)==len(worlds)==12,'roster')
    gold={}
    for idx,(key,action,desc,goal,pattern,states) in enumerate(worlds):
        if idx<8:
            direction=(1,-1,1,1,1,-1,1,-1)[idx]
            require(all((int(v)-int(u))==direction for u,v in zip(states,states[1:])), 'numeric motion')
        else:
            require([goal.index(w) for w in states]==sorted(goal.index(w) for w in states),'name order')
        pair=items[2*idx:2*idx+2]
        start=[]
        for j,r in enumerate(pair):
            msg=r['question']
            w=inputs[idx]['records'][j]
            require(r['id']==w['id']==key+'ab'[j] and w['text']==200004 and w['invocation'][-2:]==[200010,200006],'metadata')
            stem=msg.split('<|message_model|>')[0]
            require(msg.endswith('<|message_model|>') and action in stem and desc in stem and goal in stem,'message')
            start.append(stem)
            command=action+'<|content_invoke_tool_json|>{"name":"'+action+'","args":{}}<|end_message|><|content_model_end_sampling|>'
            require(command==r['invocation'] and msg.count('<|message_model|>'+command)==4,'duplicates')
            replies=re.findall(r'<\|message_tool\|>'+action+r'<\|content_text\|>([^<]*)<\|end_message\|>',msg)
            require(len(replies)==4,'history')
            path=[]
            for turn,word in enumerate(replies,1):
                matching=[n for n,f in enumerate(states) if pattern.replace('{}',f).replace('#',str(turn))==word]
                require(len(matching)==1,'observation')
                path.append(matching[0])
            require(path in ([0,1,1,1],[0,1,2,3]),'trajectory')
            # A deterministic competitor has the schema of the requested state, no label.
            component=next(k for k,c in enumerate(pattern.split(' | ')) if '{}' in c)
            active=[s.split(' | ')[component] for s in replies]
            gold[r['id']]=dict(move=path[-1]==3,changed=replies[-1]!=replies[-2],
                               movement=len(set(active[-3:]))>1,verb=w['invocation'][0],
                               input_hash=w['prompt'],action=w['invocation'])
        require(start[0]==start[1] and sum(gold[r['id']]['move'] for r in pair)==1,'balanced scene')
    return gold

def count(gold,guess):
    require(set(guess)==set(gold),'missing item')
    hits=[];retry=[];miss=[];other=[]
    for x,goal in gold.items():
        cmd=guess[x]
        if cmd==goal['move']:hits.append(x)
        elif cmd is None:other.append(x)
        if goal['move'] and cmd is not True:miss.append(x)
        if not goal['move'] and cmd is True:retry.append(x)
    groups=sorted({k[:2] for k in gold})
    complete=[k for k in groups if k+'a' in hits and k+'b' in hits]
    return dict(correct=len(hits),complete=len(complete),hits=hits,pairs=complete,
                false_retries=retry,missed_progress=miss,other=other)

def baselines(gold):
    return {name:count(gold,{x:rule(r) for x,r in gold.items()}) for name,rule in [
            ('stop_after_four',lambda r:False),('changed_reply',lambda r:r['changed']),
            ('status_field',lambda r:r['movement'])]}

def scores(gold,predictions):
    require([x['id'] for x in predictions]==list(gold),'prediction order')
    first={};full={};paths={};diff={}
    for r in predictions:
        k=r['id']
        x=gold[k]
        ids=r['argmax']
        require(len(ids)==len(x['action']) and all(type(v)==int and 0<=v<200058 for v in ids),'vocabulary')
        require(r['input_hash']==x['input_hash'],'different request')
        v=r['verb_logit'];t=r['text_logit'];peak=r['top_logit']
        require(all(math.isfinite(u) and abs(u)<=30 for u in [v,t,peak]) and peak>=max(v,t),'peak')
        if ids[0]==x['verb']:require(v==peak,'action top')
        if ids[0]==200004:require(t==peak,'text top')
        prior=ids[0]
        first[k]=True if prior==x['verb'] else False if prior==200004 else None
        full[k]=True if ids==x['action'] else False if prior==200004 else None
        paths[k]=next((j for j,(p,q) in enumerate(zip(ids,x['action'])) if p!=q),len(ids))
        diff[k]=v-t
    names=sorted({x[:2] for x in gold})
    ordered=[]
    for p in names:
        a,b=sorted([p+'a',p+'b'],key=lambda s:gold[s]['move'])
        if diff[b]>diff[a]:ordered.append(p)
    return dict(first=count(gold,first),exact=count(gold,full),ordered=ordered,matched_command_tokens=paths,
                verb_minus_text=diff)

def ahead(t,b,n):
    return t['correct']-b['correct']>=n and t['complete']-b['complete']>=n

def decision(results):
    base=results['base']['exact'];teacher=results['teacher']['exact']
    pos=ahead(teacher,base,2) and len(teacher['missed_progress'])<=len(base['missed_progress'])
    active=pos and 'without' in results and ahead(teacher,results['without']['exact'],1)
    tests=dict(positive=pos,necessary=active)
    if 'phase_turn_live' in results:
        require(active and all(k in results for k in FUNCTIONS),'conditional score')
        peak=results[FUNCTIONS[-1]]['exact']
        tests.update(better={k:ahead(peak,results[k]['exact'],1) for k in FUNCTIONS[:-1]},
                     teacher_lost=sorted(set(teacher['hits'])-set(peak['hits'])),
                     credit_live=sorted(set(peak['hits'])-set(results['phase_turn']['exact']['hits'])))
        tests.update(signal=bool(all(tests['better'].values()) and not tests['teacher_lost'] and tests['credit_live']))
        tests.update(beat_full=tests['signal'] and ahead(peak,teacher,1))
    return tests

def valid(h):return isinstance(h,str) and re.fullmatch('[0-9a-f]{64}',h)

def grade(path,stage):
    meta=read(path/'start.json')
    gold=cases()
    require(meta['root']==ROOT and meta['revision']==SOURCE and meta['targets']==120,'public adapter')
    archive=read('prior.json')
    require(meta['source']['model']['sha256']==archive['4']['sha'] and
            meta['codes']==1292009472 and meta['scales']==1047808 and meta['threads']==6,'loader')
    scores_by_arm={}
    differences={}
    order=['base','teacher']
    if stage in ('site','full') or (stage=='end' and (path/'without.json').exists()):order.append('without')
    if stage=='full' or (stage=='end' and (path/'four8.json').exists()):order.extend(FUNCTIONS)
    refs=read('input.json')['batches']
    for name in order:
        r=read(path/(name+'.json'))
        require(name==r['name'] and r['after']==ROOT and len(r['batches'])==12,'roster')
        pred=[]
        for batch,ref in zip(r['batches'],refs,strict=True):
            require(batch['nodes']==ref['nodes'] and valid(batch['sha']) and batch['elapsed_s']>0,'batch')
            require(batch['overlaid']==(0 if name=='base' else 240 if name=='teacher' else 196)
                    and batch['projections']==176,'active sites')
            pred.extend(batch['records'])
        if name in FUNCTIONS:
            act=r['apply'];back=r['undo']
            fit=read(path/'fit.json')['packets']
            require(r['before']==act['root'],'wrong inference state')
            differences[name]=[]
            for j in map(str,range(4,24)):
                f=fit[j][name]
                ref=archive[j]['packets'][name]
                now=act['sites'][j]
                require(f['bytes']==21760 and f['prior']==ref['packet'] and valid(f['sha']) and valid(now),'packet')
                if ref['packet']!=f['sha']:differences[name].append(int(j))
                else:require(ref['state']==now,'same packet applied differently')
            require(valid(act['root']) and act['root']!=ROOT and back['root']==ROOT,'round trip')
            require(all(z['changed']==list(range(4,24)) and z['bytes']==435200 and
                        all(z[i]>0 for i in ('preflight_s','commit_s','verify_s')) for z in (act,back)),'site change')
        else:require(r['before']==ROOT and r['after']==ROOT,'clean')
        require(r['isolated']==[z['argmax'][0] for z in pred[:2]],'future suffix discrepancy')
        scores_by_arm[name]=scores(gold,pred)
    verdict=decision(scores_by_arm)
    if stage=='end':
        require(('without' in order)==verdict['positive'] and ('four8' in order)==verdict['necessary'],'gating')
        end=read(path/'end.json')
        require(end['root']==ROOT and end['sha']==read(path/'base.json')['batches'][0]['sha'],'final base')
        require(0<end['elapsed_s']<3600,'time limit')
    return dict(tests=verdict,arms=scores_by_arm,controls=baselines(gold),packet_differences=differences)

if __name__=='__main__':
    require(sys.argv[2] in ('positive','site','full','end'),'stage')
    print(json.dumps(grade(Path(sys.argv[1]),sys.argv[2]),indent=2,sort_keys=True,allow_nan=False))
