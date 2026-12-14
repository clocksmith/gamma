"""Read the compressed program, ordering, clocks and inert syntax trees without model access."""
from __future__ import annotations
import hashlib,math,json,sys
from pathlib import Path
from policy_audit import assess,rows
from audit_functions import need,read,SITE,facts

STUDENTS=('q2','fwht','shift','real','sibling')
DIRECT=STUDENTS[:2]
PAIRED=STUDENTS[2:]
REMOVED=('no-spin','no-wave','no-both')
ARM=STUDENTS+REMOVED
SEAL=dict(q2=b'Q212',fwht=b'FW12')


def digest(b):return hashlib.sha256(b).hexdigest()


def payload(file,arm):
    b=file.read_bytes()
    need(len(b)==4092 and b[:4]==SEAL.get(arm,b'GS12') and b[-32:]==hashlib.sha256(b[:-32]).digest(),'header or digest')
    if arm not in DIRECT:
        kinds={'shift':0,'real':4,'sibling':3,'no-spin':2,'no-wave':1,'no-both':0}
        for j,site in enumerate((11,17,23)):
            idx=16+1348*j
            need(b[idx:idx+4]==bytes((site,0,kinds[arm],2)),'instruction')
        if arm in REMOVED:
            parent=bytearray((file.parent/'sibling.bin').read_bytes()[:-32])
            for j in range(3):
                i=16+1348*j
                parent[i+2]=kinds[arm]
                for w in range(i+388,i+1348,5):
                    if kinds[arm]!=1:parent[w]=0
                    if kinds[arm]!=2:parent[w+1:w+3]=b'\0\0'
            need(b[:-32]==parent,'removal touched an unrelated byte')
    return digest(b)


def learn(folder,source,skill,arm,events):
    d=folder/skill
    old=source/'policies-run'/skill
    actual=read(d/'initial.json')
    original=read(old/'initial.json')
    need(all(original[k]==actual[k] for k in ('inputs','sha','initial')),'fitting source')
    for key in ('11','17','23'):
        a=actual['energy'][key]['singular']
        b=original['energy'][key]['singular']
        need(len(a)==len(b)==4 and all(math.isclose(u,v,rel_tol=1e-5) for u,v in zip(a,b)),'spectrum')
    prev=read(old/'rank4-fit.json')
    data=read(d/(arm+'-fit.json'))
    need(data['packet']==dict(sha=payload(d/(arm+'.bin'),arm),bytes=4092),'encoded')
    keys=('ids','step','epoch','n','nodes')
    updates=[z for z in events if z['event']=='update' and z['skill']==skill and z['arm']==arm]
    need(len(data['steps'])==len(updates)==len(prev['steps'])==24,'budget')
    for a,b,c in zip(data['steps'],prev['steps'],updates):
        need(all(a[key]==b[key] for key in keys) and all(v==c[k] for k,v in a.items()),'training trace')
    ref=data['fit']
    need(ref['n']==prev['fit']['n']==sum(r['n'] for r in ref['batches']) and
         ref['hits']==sum(r['hits'] for r in ref['batches']),'fit')
    need(math.isclose(ref['loss']*ref['n'],sum(q['loss']*q['n'] for q in ref['batches'])),'fit loss')
    witness=data['checks']
    if arm in PAIRED:
        need(witness['leave']['states']==SITE and witness['entry']['states']!=SITE,'fit root')
        state=witness['entry']['states']
    else:
        need(witness['live_bytes']==64512,'expanded rank one')
        state=SITE
    return dict(tokens=ref['n'],hits=ref['hits'],loss=ref['loss'],fit_s=data['total_s']+actual['seconds'],
                state=state,sha=data['packet']['sha'])


def steps(allowed,arm):
    for k in allowed:
        yield k,k,[k]+(['AB'] if len(allowed)>1 and arm not in REMOVED else [])
        yield '','clear-'+k,[]
    if len(allowed)>1 and arm in STUDENTS:
        for group in ('AB','BA'):
            yield group,group,['AB']
            if group=='AB' and arm=='sibling':
                yield 'B','peel',['B','AB']
                yield '','clear-peel',[]
            else:yield '','clear-'+group,[]


def qualifying(n,teacher,counts,miss):
    controls=STUDENTS[:-1]
    ready=not miss and n>=max(5,teacher)
    independent=all(n>=counts.get(k,9)+2 for k in controls)
    removals=all(n>=counts.get(k,9)+2 for k in REMOVED)
    return dict(solo=ready,compact=ready and independent,attribution=ready and independent and removals)


def combination(n,loss):
    need(set(n)=={'A','B','AB','BA'},'joint terms')
    return min(n['AB'],n['BA'])>=max(10,n['A']+3,n['B']+3) and not any(loss[t] for t in ('AB','BA'))


def report(folder,source):
    control=read(source/'policies-verdict.json')
    eligible=''.join(k for k in 'AB' if control['enroll'][k]['qualified'])
    manifest=read(source/'policies.json')
    gold=read(source/'retain.json')
    ref=read(source/'policies-run/opening.json')
    start=read(folder/'opening.json')
    end=read(folder/'closing.json')
    need(start['eligible']==eligible and eligible and start['full']==end['whole']==control['whole'],'identity')
    need(start['root']==SITE==end['root'],'root')
    need(start['facts']['raw_sha']==ref['facts']['raw_sha']==end['facts']['raw_sha'],'return')
    first=facts(start,gold)
    need(sum(first)==control['ordinary'],'replay')
    log=[json.loads(x) for x in (folder.parent/'enacted-log.jsonl').read_text().splitlines()]
    need(log[0]['event']=='loaded' and log[1]['event']=='open' and log[-1]['event']=='closed','log bounds')
    boundary=[i for i,v in enumerate(log) if v['event']=='training-complete']
    need(len(boundary)==1 and not any(v['event']=='generated' for v in log[:boundary[0]]) and
         not any(v['event'] in ('update','fit') for v in log[boundary[0]:]),'chronology')
    info={k:{} for k in eligible}
    exclusions=[]
    for k in eligible:
        for arm in STUDENTS:
            failure=folder/k/(arm+'-failed.json')
            if failure.exists():
                need(arm in PAIRED and read(failure)['arm']==arm,'exclusion')
                exclusions.append(k+'-'+arm)
                continue
            info[k][arm]=learn(folder,source,k,arm,log)
        if 'sibling' in info[k]:
            for arm in REMOVED:payload(folder/k/(arm+'.bin'),arm)
    truth=rows()
    expected=[]
    branches={}
    transitions=[]
    measured={}
    for arm in ARM:
        allowed=''.join(k for k in eligible if (arm if arm in STUDENTS else 'sibling') in info[k])
        if not allowed:continue
        states={}
        prev=''
        trace=read(folder/(arm+'-trace.json'))
        for q,(state,tag,groups) in zip(trace,steps(allowed,arm),strict=True):
            need(q==read(folder/('state-'+arm+'-'+tag+'.json')) and q['tag']==tag and q['state']==state,'transition')
            local=arm not in DIRECT
            need(q['packet']==len(state)*4092 and q['decoded']==(0 if local else 64512*len(state)),'sizes')
            if local:
                p=q['frames']
                need(p['states']==q['sha'] and p['source_count']==len(prev) and p['count']==len(state),'image')
                need(p['steps']==3*(len(prev)+len(state)) and p['packet_bytes']==q['packet'] and
                     all(v[:2]==[0,0] for v in p['counts'].values()),'sweeps')
                need((q['sha']==SITE)==(state==''),'mutation')
                if len(state)==1 and arm in PAIRED:need(info[state][arm]['state']==q['sha'],'serve vs fit')
            else:need(q['frames'] is None and q['sha']==SITE,'unmerged')
            transitions.append(dict(arm=arm,from_state=prev,to=state,tag=tag,sha=q['sha'],
                          workspace=q['frames']['packed_workspace'] if local else q['decoded'],s=q['elapsed']))
            prev=state
            if not groups:continue
            keep=facts(q,gold)
            lost=[v['id'] for v,a,b in zip(gold,first,keep) if a and not b]
            need(set(q['outputs'])==set(groups),'outputs')
            item=dict(lost=lost,correct=sum(keep),logits=q['facts']['raw_sha'],sha=q['sha'],outputs=q['outputs'])
            if tag=='peel':need(item==states['B'],'mismatch after peeling A')
            states[tag]=item
            for group in groups:
                label=group+'-'+arm+'-'+tag
                record=read(folder/(label+'.json'))
                scores=read(folder/(label+'-judged.json'))
                need(q['outputs'][group]==record['outputs'],'generation hash')
                measured[label]=assess(label,record,scores,manifest,truth[group])
                expected.append(label)
        need(not prev,'unfinished state')
        branches[arm]=states
    need(expected==[v['arm'] for v in log if v['event']=='generated'],'all output receipts')
    gates={}
    for k in eligible:
        count={arm:len(measured[k+'-'+arm+'-'+k]['correct']) for arm,s in branches.items() if k in s}
        nauc=len(control['scores'][k+'-lora']['correct'])
        gates[k]=dict(counts=count,teacher=nauc)
        if 'sibling' in count:
            gates[k].update(qualifying(count['sibling'],nauc,count,branches['sibling'][k]['lost']))
        else:gates[k].update(solo=False,compact=False,attribution=False)
    joint={}
    for arm,s in branches.items():
        if 'AB' in s:
            n={k:len(measured['AB-'+arm+'-'+k]['correct']) for k in ('A','B','AB','BA')}
            joint[arm]=dict(counts=n,qualified=combination(n,{k:v['lost'] for k,v in s.items()}))
    return dict(root=SITE,whole=end['whole'],gates=gates,excluded=exclusions,training=info,live=branches,
                joint=joint,moves=transitions,scores=measured,elapsed=end['elapsed_s'],peak=end['peak'])


if __name__=='__main__':
    print(json.dumps(report(Path(sys.argv[1]),Path(sys.argv[2])),indent=1,sort_keys=True))
