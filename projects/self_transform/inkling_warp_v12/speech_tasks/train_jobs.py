"""Standard three-site rank four only, after the distinct task rank screen closes.
No compact direction search. This host never requires evaluation answers.
"""
from pathlib import Path
import os,sys,json,gc,time
import torch as t
from build_jobs import TK,CONTRACT,LIMIT,STOP,need,pin,canonical,sha
from schedule_jobs import groups,read
import fit_calls as rank
import target_loss as cost
import rank_factors as factors
import learn_seq as archive
import peft_session as ps
from run_policy import PolicyStream,SITE
import measure

P=Path('speech_tasks')
OUT=Path('speech-runs')
tick=time.perf_counter


def trace(batch):
    """Use the actual shared-prefix tree limit. Match target_loss.trace otherwise."""
    from run import Paths
    rows=[r['ids']+r['goal'][:-1] for r in batch]
    need(len(rows)==8 and max(map(len,rows))<=512,'batch')
    tree=Paths(rows)
    need(len(tree.ids)<=900,'tree budget')
    labels=[];queries=[]
    for sample,last,seq in zip(batch,tree.ends,rows,strict=True):
        x=t.where(tree.dist[last]>=0)[0].tolist()
        need([tree.ids[i] for i in x]==seq,'actual path')
        goal=sample['goal']
        need(goal[-1]==STOP and STOP not in goal[:-1],'stop')
        which=x[len(sample['ids'])-1:]
        need(len(which)==len(goal),'causal window')
        for j,q in enumerate(which):
            previous=[tree.ids[k] for k in t.where(tree.dist[q]>=0)[0].tolist()]
            need(previous==sample['ids']+goal[:j],'future tokens')
        queries+=which
        labels+=goal
    tree.ends=queries
    return tree,t.tensor(labels,dtype=t.long),len(labels)


def config(task,tok):
    x=read(P/(task+'-inputs.json'))
    need(not any(P.glob('*-judge*')) and not any(P.glob('*-index*')),'answer manifests')
    groups_,plan=groups(task,x,tok)
    need(plan==read(P/(task+'-schedule.json')),'sealed inputs')
    return x,groups_,plan


def check_batches(rows,plan):
    checked=0
    for e in range(4):
        for examples,meta in zip(cost.order(rows,e,8),plan['fit'][str(e)],strict=True):
            tr,y,n=trace(examples)
            need(meta==dict(keys=[x['case'] for x in examples],nodes=len(tr.ids),n=n),'placement')
            if tr.total<=900:
                old,oy,oc=cost.trace(examples)
                need(t.equal(y,oy) and n==oc and tr.ids==old.ids and tr.ends==old.ends and
                     t.equal(tr.dist,old.dist),'ordinary parity')
                checked+=1
    need(checked>=1,'overlap with older precheck')
    return checked


def allowed():
    v=read(P/'rank-decision.json')
    keys={'external','rank_gap','beats_base','beats_retrieval','beats_external','retained','fit'}
    need(set(v['checks'])==keys and all(type(b) is bool for b in v['checks'].values()),'rank decision shape')
    need(v['checks']['rank_gap']==(v['net']>=20) and v['pp']==100*v['net']/128,'rank gap')
    need(v['eligible'] is False and not all(v['checks'].values()) and v['checks']['external'],'wrong branch')
    need(Path('slot-ranks/closing.json').exists(),'pending rank curve')


def collect(out,task,owner,arm,inputs,plan,hooks):
    cell='base' if arm=='r4' else arm
    total={}
    data=[]
    for j,b in enumerate(plan['requests'][cell]):
        part={k:inputs[cell][k] for k in b['keys']}
        prev,costs=owner.generate(part,hooks,LIMIT)
        need(set(prev)==set(part) and not set(total)&set(prev),'partition')
        need(all(costs[k]==b[k] for k in ('nodes','prefix','keys')) and costs['inputs']==b['stored'],'prompt')
        total.update(prev)
        data.append(costs)
        archive.event('utterances',task=task,arm=arm,batch=j,seconds=costs['seconds'],
                      requests=len(part),emitted=costs['emitted'],sha=costs['output_ids'])
    need(len(total)==48,'cases')
    raw=canonical(total).encode()
    with (out/(arm+'.private')).open('xb') as f:f.write(raw)
    record=dict(task=task,arm=arm,batches=data,sha=sha(raw),n=len(total),
                seconds=sum(v['seconds'] for v in data),tokens=sum(map(len,total.values())))
    ps.record(out/(arm+'.json'),record)
    archive.event('predictions',task=task,arm=arm,sha=sha(raw))


def run():
    from run import initialize,model,root,tokenizer
    need(t.get_num_threads()==6 and sha((root/'tokenizer.json').read_bytes())==TK,'backend')
    catalog={}
    for name in CONTRACT:
        pre=tick()
        x,arms,plan=config(name,tokenizer)
        setup=tick()-pre
        count=check_batches(x['fit'],plan)
        catalog[name]=(x,arms,plan,setup,count)
    if sys.argv[1:]==['--checks']:
        print('Checked',[(k,stats[-1],stats[2]['max_serial']) for k,stats in catalog.items()])
        return
    need(sys.argv[1:]==['--fit'],'mode')
    allowed()
    cost.trace=trace
    start=tick()
    OUT.mkdir()
    t.set_grad_enabled(False)
    keep=measure.keep(tokenizer)
    m=initialize()
    rt=archive.setup(m,model,os.environ['LIFT'])
    owner=PolicyStream(m,model,rt)
    first=archive.stamp(m)
    ref=owner.full([q[2] for q in keep])
    opening=read('slot-ranks/opening.json')
    q=ps.summary(ref,None)
    need(first==opening['whole'] and rt.root==SITE and q==opening['probes'],'reference state')
    ps.record(OUT/'opening.json',dict(whole=first,root=SITE,probes=q,elapsed=tick()-start,
            parity=owner.parity(keep),comparisons={k:v[-1] for k,v in catalog.items()}))
    owner.release()
    for task in CONTRACT:
        x,_,plan,_,_=catalog[task]
        rank.OUT=OUT/task
        rank.OUT.mkdir()
        archive.event('new-task',name=task)
        init,_=rank.initial(m,rt,x['fit'],plan,model)
        rank.train(m,rt,x['fit'],4,init,plan,model)
        del init
        gc.collect()
        need(archive.gqa.anchors(rt.matrices)==SITE,'mutated projections')
    archive.event('both-frozen',elapsed=tick()-start)
    for task in CONTRACT:
        x,inputs,plan,setup,_=catalog[task]
        rank.OUT=OUT/task
        hooks=[factors.unpack((rank.OUT/'r4.bin').read_bytes())]
        rank.diagnose(m,x['fit'],plan,model,'r4',hooks)
        for arm in ('base','r4','fixed','retrieved'):
            active=hooks if arm=='r4' else []
            rank.readouts(m,rt,owner,arm,keep,active,ref)
            collect(rank.OUT,task,owner,arm,inputs,plan,active)
            owner.release()
            gc.collect()
            archive.stable(m,rt)
            z=owner.full([row[2] for row in keep])
            need(t.equal(ref.view(t.int32),z.view(t.int32)) and archive.gqa.anchors(rt.matrices)==SITE,'cleanup parity')
            ps.record(rank.OUT/(arm+'-clear.json'),dict(root=SITE,restore=ps.summary(z,None),shared_setup_s=setup))
        del hooks,active
    need(first==archive.stamp(m),'model digest')
    ps.record(OUT/'closing.json',dict(whole=first,root=SITE,probe=q['sha'],elapsed=tick()-start,peak=ps.peak()))
    archive.event('closed',whole=first,elapsed=tick()-start)


if __name__=='__main__':run()
