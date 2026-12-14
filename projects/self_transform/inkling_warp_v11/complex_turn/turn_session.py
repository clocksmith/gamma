"""Ablate two sites in the otherwise complete published adapter. Keep active interpretations explicit."""
import gc, json, time, resource, sys
from pathlib import Path
import torch as t
import complex_map as cx
import train_functions as fit
import public_data as data
import peft_session as peft
import peft_grid as pg
from complex_map import check
from fit_real import PINS, MOD

KEYS=((17,MOD),(23,MOD))
ORDER=('base','teacher','without','linear','alternative','ablated','complex','external','restored')
LABELS={'Ask first':[32769,150135],'Bay A':[30857,149897],'Bay B':[30857,149939],'Try again':[32726,151433]}

class Reading(peft.Attention):
    # Compute precisely the same changed projections from the clean live rows at use time.
    simulated=None
    def read(self,x,i,name):
        k=(i,name)
        if self.simulated is None or k not in self.simulated:
            return super().read(x,i,name)
        check(k not in self.overlay,'duplicated change')
        self.count[k]+=1
        arm,c=self.simulated[k]
        q=self.st.q[k]
        s=self.st.scale[k]
        w=t.empty_like(q,dtype=t.float32)
        self.peak=max(w.nbytes,self.peak)
        for start in range(0,len(q),cx.TILE):
            sl=slice(start,start+cx.TILE)
            w[sl]=cx.lift(q[sl],s[sl],c.u[sl]@c.v,arm,c)
        w.mul_(s)
        return x@w.T

def change(st,packets,roots,current,undo):
    begin=time.perf_counter()
    state,prior_hash=st.snapshot()
    check(state==current and set(packets)==set(KEYS),'transaction start')
    if not undo:check(current==st.initial,'unclean base')
    pending={k:cx.decode(packets[k],k[0],roots[k],tuple(st.q[k].shape)) for k in KEYS}
    decoded=time.perf_counter()
    for k,(arm,a) in pending.items():
        cx.walk(st.q[k],st.scale[k],a,arm,undo)
    t1=time.perf_counter()
    for k,(arm,a) in pending.items():
        cx.walk(st.q[k],st.scale[k],a,arm,undo,write=True)
    t2=time.perf_counter()
    end,post_hash=st.snapshot()
    changed=[k for k in current['codes'] if current['codes'][k]!=end['codes'][k]]
    check(set(changed)=={f'model.layers.{i}.'+name for i,name in KEYS},'collateral bytes')
    if undo:check(end==st.initial,'inverse')
    return dict(state=end,total_s=time.perf_counter()-begin,prior_s=prior_hash,
                decode_s=decoded-begin-prior_hash,pre_s=t1-decoded,commit_s=t2-t1,hash_s=post_hash)

def compile_site(k,st,pair,gain,root,pick,baseline):
    start=time.perf_counter()
    q,s=st.q[k],st.scale[k]
    a,b=pair
    teacher=(b.double()@a.double())*gain
    u,v,d=fit.svd(a,b,gain)
    levels=t.tensor([float(teacher.square().mean().sqrt()),float((q.double()*s).square().mean().sqrt())],
                    dtype=t.float64)
    log=dict(prepare_s=time.perf_counter()-start,root=root,source_sha=cx.sha(a,b),arms={})
    models={}
    for arm in dict.fromkeys(['linear',baseline,pick]):
        start=time.perf_counter()
        initial=fit.initial(arm,u,v,levels)
        c,trace=fit.fit(arm,initial,q,s,teacher)
        packet=cx.encode(arm,k[0],root,c)
        checked,cp=cx.decode(packet,k[0],root,tuple(q.shape))
        stats=cx.walk(q,s,cp,checked,target=teacher)
        models[arm]=packet
        log['arms'][arm]=dict(sha=cx.sha(packet),length=len(packet),fit_and_measure_s=time.perf_counter()-start,
                              trace=trace,fn=c.fn.float().tolist(),sse=stats['sse'],ss=float(teacher.square().sum()))
        if arm==pick:
            c.fn.zero_()
            models['ablated']=cx.encode(arm,k[0],root,c)
    out=dict(linear=models['linear'],alternative=models[baseline],complex=models[pick],ablated=models['ablated'])
    log['packets']={n:cx.sha(packet) for n,packet in out.items()}
    return out,log

def prompt(rule,text):
    return (f'<|message_system|><|content_text|>{rule}<|end_message|>'
            '<|message_system|><|content_text|>Thinking effort level: 0<|end_message|>'
            f'<|message_user|><|content_text|>{text}<|end_message|><|message_model|><|content_text|>')

def run_ids(m,paths,seqs,overlay,gain,teacher,save):
    start=time.perf_counter()
    m.active=[]
    m.attention.count.clear()
    m.attention.overlay=overlay
    m.attention.gain=gain
    tree=paths(seqs)
    m.dist=tree.dist
    m.conv=tree.conv
    ts=time.perf_counter()
    y=m.hidden(tree.ids)[tree.ends]
    t1=time.perf_counter()
    z=m.logits(y).contiguous()
    t2=time.perf_counter()
    check(z.shape==(16,200058) and t.isfinite(z).all(),'vocabulary')
    record=dict(**m.attention.verify(),prefill_s=t1-ts,readout_s=t2-t1,pack_s=ts-start,
                logit_sha=cx.sha(z),hidden_sha=cx.sha(y),ids=z.argmax(1).tolist(),
                tokens=tree.total,nodes=len(tree.ids))
    m.attention.overlay={}
    if teacher is not None:
        # Report only the positions for which the prefixes still agree.
        tz=teacher['logits']
        same=[j for j,x in enumerate(seqs) if x==teacher['seqs'][j]]
        a,b=tz[same].double(),z[same].double()
        kl=(a.softmax(1)*(a.log_softmax(1)-b.log_softmax(1))).sum(1)
        record.update(indices=same,kl=kl.tolist(),max_abs=(a-b).abs().amax(1).tolist())
    return record,(dict(logits=z,seqs=seqs) if save else None)

def generate(m,paths,tokenizer,seqs,mode,overlay,gain,teacher):
    rounds=[]
    saved=[]
    for step in range(3):
        r,cache=run_ids(m,paths,seqs,overlay,gain,teacher[step] if teacher else None,mode=='teacher')
        rounds.append(r)
        if cache is not None:saved.append(cache)
        seqs=[seq+[v] for seq,v in zip(seqs,r['ids'],strict=True)]
    items=[dict(tokens=x[-3:],text=tokenizer.decode(x[-3:],skip_special_tokens=False)) for x in seqs]
    return dict(rounds=rounds,items=items),saved

def main():
    check(sys.argv[1:]==['--public-factors'],'requires explicit data opt-in')
    from run import model,initialize,Paths,tokenizer,root
    from batches import PIN
    check(data.digest((root/'tokenizer.json').read_bytes())==PIN,'tokenizer')
    check(all(tokenizer.encode(s).ids==ids for s,ids in LABELS.items()),'label tokens')
    check(tokenizer.encode('<|end_message|>').ids==[200010],'stop id')
    tasks=json.loads(Path('turns.json').read_text())
    seqs=[tokenizer.encode(prompt(tasks['policy'],r[1])).ids for r in tasks['items']]
    Paths([x+[32]*2 for x in seqs])
    manifest=json.loads((root/'manifest.json').read_text())['tensors']
    choice=json.loads(Path('choices.json').read_text())
    records=data.roster()
    pin,row=records[5]
    check(row['targets']==120 and row['rank']==32 and row['alpha']==32,'reference')
    started=time.perf_counter()
    m=initialize()
    check(all(cx.sha(m.layers[i][k].bfloat16().view(t.int16))==PINS[i] for i,k in KEYS),'original matrices')
    st=pg.Lattice(m,data.union(records))
    m.attention=Reading(st)
    m.__class__=peft.install(model)
    check(st.initial['root']==choice['root'],'wrong checkpoint')
    load_s=time.perf_counter()-started
    factors,files=data.read_public(pin,row,manifest)
    gain=row['alpha']/row['rank']
    remaining={k:v for k,v in factors.items() if k not in KEYS}
    check(len(remaining)==118,'all other targets')
    roots={k:cx.sha(st.q[k],st.scale[k]) for k in KEYS}
    info=dict(repo=pin['name'],revision=pin['commit'],base=st.initial,ledger=st.ledger,targets=files,
              load_s=load_s,prepared={},torch=t.__version__,tokens=[len(x) for x in seqs],initial_hash_s=st.initial_hash_s)
    peft.say('preparing two sites')
    programs={a:{} for a in ('linear','alternative','ablated','complex')}
    # Use one math thread to reproduce the geometric experiment. Restore six before generation.
    t.set_num_threads(1)
    t.use_deterministic_algorithms(True)
    for k in KEYS:
        use=choice['sites'][str(k[0])]
        check(roots[k]==use['base'] and cx.sha(*factors[k])==use['factors'],'source mismatch')
        compiled,meta=compile_site(k,st,factors[k],gain,roots[k],choice['complex'],use['alternative'])
        info['prepared'][str(k[0])]=meta
        for name,packet in compiled.items():programs[name][k]=packet
        peft.say('compiled',k[0])
    del compiled
    t.use_deterministic_algorithms(False)
    t.set_num_threads(6)
    peft.record('observed/start.json',info)
    teacher=None
    for name in ORDER:
        peft.say('run',name)
        row=dict(mode=name)
        if name in programs:
            row['apply']=change(st,programs[name],roots,st.initial,False)
        if name=='external':
            m.attention.simulated={k:cx.decode(programs['complex'][k],k[0],roots[k],tuple(st.q[k].shape)) for k in KEYS}
        overlay={} if name in ('base','restored') else (factors if name=='teacher' else remaining)
        signals,saved=generate(m,Paths,tokenizer,seqs,name,overlay,gain,teacher)
        row.update(signals)
        m.attention.simulated=None
        if name=='teacher':
            teacher=saved
            del factors
        if name in programs:
            row['undo']=change(st,programs[name],roots,row['apply']['state'],True)
        else:
            state,sec=st.snapshot()
            check(state==st.initial,'dirty model')
            row.update(state=state,state_s=sec)
        row['rss_kib']=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        row['elapsed_s']=time.perf_counter()-started
        peft.record('observed/'+name+'.json',row)
        del overlay,saved
        gc.collect()
    peft.say('done')

if __name__=='__main__':main()
