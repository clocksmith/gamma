"""Replay host/device parity. A changed token counts even if both functions pass the grid."""
from pathlib import Path
import hashlib,math,json,sys
from audit_functions import read,need,goals,SITE
import itertools

WALK=('','A','AB','B','','B','BA','A','','BC','ABC','BC','C','')
MAP=dict(sibling='A',cross='B',real='C')


def status(old,new):
    need(len(old['top'])==len(new['top'])==16,'fact count')
    differences=[]
    for a in ('yes','no'):
        differences.extend(abs(x-y) for x,y in zip(old[a],new[a],strict=True))
    flip=lambda x:[a>b for a,b in zip(x['yes'],x['no'],strict=True)]
    need(all(math.isfinite(z) for z in differences),'finite')
    return dict(first_changed=sum(a!=b for a,b in zip(old['top'],new['top'],strict=True)),
                answer_changed=sum(a!=b for a,b in zip(flip(old),flip(new),strict=True)),absolute=max(differences))


def check(d,cpu,base):
    tasks=read(base/'functions.json')['dev']['base']
    st=read(d/'provision.json')
    end=read(d/'closing.json')
    setup=st['setup']
    need(st['other']==end['other'] and st['whole']==read(cpu/'opening.json')['full'],'startup')
    need(setup['expired']==[True]*3 and setup['backup_weight_bytes']==0 and setup['upload_bytes']==84934656,'release')
    roots=setup['digests']['roots']
    flat=setup['digests']['flat']
    names=setup['digests']['names']
    need(flat['']==SITE and names['']=='' and set(names)==set(WALK),'membership')
    hashes={tag:hashlib.sha256((cpu/(name+'.bin')).read_bytes()).hexdigest() for name,tag in MAP.items()}
    for x in names:
        need(names[x]=='.'.join(hashes[k] for k in x),'registration')
        need(len(roots[names[x]])==3,'root count')
    for name,tag in MAP.items():
        need(flat[tag]==read(cpu/(name+'.json'))['action']['install']['states'],'CPU destination')
    transfer=end['transfers']
    need(transfer['end']['closing']==transfer['bound']['opening']==SITE and not transfer['end']['unhandled'],'teardown')
    need([x['bytes'] for x in transfer['provision']]==[28311552]*3,'shape')
    need(transfer['bound']['returnBytes']==100,'tree bytes')
    steps=[]
    seen={}
    def move(src,dst,info):
        need(info['before']==src and dst==info['attempt']==info['after'] and info['code']==0,'command')
        need(info['current']==names[dst] and info['trees']==roots[names[dst]],'digest')
        need(info['active']==4092*len(dst) and 0<info['total_ms']<=1000*info['seconds']+.05,'timing')
        steps.append(info['total_ms'])
    def direct(x):
        need([v[0] for v in x['calls']]==[11,17,11,17,11,17,23]*2,'forward sites')
        return (x['complete'],x['facts']['sha'])
    for i,label in enumerate(WALK):
        x=read(d/f'step-{i:02d}.json')
        need(x['state']==label and x['repeat'],'repeat')
        if i:move(WALK[i-1],label,x['move'])
        need(direct(x)==seen.setdefault(label,direct(x)),'logit drift')
    need(direct(end['end'])==seen[''],'initial and final')
    outcomes={}
    calls=(1+len(WALK))*14
    for arm in ('base','rank4','q2','sibling','cross'):
        cpu_int=read(cpu/(arm+'.json'))
        hybrid=read(d/(arm+'.json'))
        tag=MAP.get(arm,'')
        if tag:
            move('',tag,hybrid['move'])
            move(tag,'',hybrid['undo'])
        if tag or arm=='base':need(seen[tag]==direct(hybrid),'ordinals')
        else:direct(hybrid)
        need(hybrid['work']['first_logits']==hybrid['complete'],'initial distribution')
        need(hybrid['dispatch']['count']==7*(3+len(hybrid['work']['elapsed'])),'site count')
        calls+=hybrid['dispatch']['count']
        c=read(cpu/(arm+'-scored.json'))
        h=read(d/(arm+'-scored.json'))
        a=goals(arm,cpu_int,c,tasks)
        b=goals(arm,hybrid,h,tasks)
        changed=sorted(i for i in h if c[i]['sha']!=h[i]['sha'])
        need(bool(changed)==(hybrid['work']['output_ids']!=cpu_int['work']['output_ids']),'identity')
        f=status(cpu_int['facts'],hybrid['facts'])
        outcomes[arm]=dict(**f,changed=changed,cpu=len(a['correct']),device=len(b['correct']),
                        calls=hybrid['dispatch']['count'],tokens=hybrid['work']['emitted'],
                        factual_ok=f['absolute']<=.25 and f['answer_changed']==0 and f['first_changed']==0,
                        native=b['correct'],s=hybrid['work']['seconds'])
    need(calls==transfer['projections'],'accounting')
    return dict(software=transfer['ready']['backend'],all_parity=all(a['factual_ok'] and not a['changed']
            for a in outcomes.values()),calls=calls,sites=SITE,repeated=True,states=len(seen),switches=len(steps),
            raw_ms=steps,session_s=end['elapsed'],outcomes=outcomes,workspace=transfer['ready']['workspace'],
            command_and_trees=transfer['bound']['resident'],transfer_in=transfer['to_worker'],transfer_out=transfer['from_worker'])


if __name__=='__main__':print(json.dumps(check(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))
