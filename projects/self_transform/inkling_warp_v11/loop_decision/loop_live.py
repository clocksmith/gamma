"""Run on the ordinary CPU architecture. Never dispatch any action to a tool."""
import gc,json,resource,subprocess,sys,time
from pathlib import Path
import torch as t
from fit_real import read,write
from complex_map import sha
import peft_session as ps
import public_data as data
import peft_grid as grid
from loop_inputs import batch,need
from loop_program import prepare,move,KEYS,ARMS

OUT=Path('observed')

def observed(m,Paths,params,seqs):
    started=time.perf_counter()
    tree=Paths(seqs)
    m.active=[]
    m.dist=tree.dist
    m.conv=tree.conv
    m.attention.overlay=params
    m.attention.gain=1.
    m.attention.count.clear()
    a=time.perf_counter()
    h=m.hidden(tree.ids)[tree.ends]
    b=time.perf_counter()
    z=m.logits(h).contiguous()
    c=time.perf_counter()
    checks=m.attention.verify()
    m.attention.overlay={}
    need(z.shape==(len(seqs),200058) and t.isfinite(z).all(),'readout')
    info=dict(sha=sha(z),hidden=sha(h),nodes=len(tree.ids),preparation_s=a-started,
              prefill_s=b-a,head_s=c-b,**checks,elapsed_s=time.perf_counter()-started)
    return info,z

def score_duo(m,Paths,params,tokens):
    seqs,rows,n=tokens
    rec,z=observed(m,Paths,params,seqs)
    need(rec['nodes']==n,'packing')
    rec['records']=[]
    ptr=0
    for w in rows:
        k=len(w['invocation'])
        col=w['invocation'][0]
        y=z[ptr:ptr+k]
        token=y.argmax(1)
        rec['records'].append(dict(id=w['id'],input_hash=w['prompt'],argmax=token.tolist(),
                top_logit=float(y[0,token[0]]),text_logit=float(y[0,w['text']]),verb_logit=float(y[0,col])))
        ptr+=k
    need(ptr==len(seqs),'branch lengths')
    return rec

def score(m,Paths,st,name,params,tokens,body=None,roots=None):
    started=time.perf_counter()
    report=dict(name=name)
    live=st.initial
    if body is not None:
        live,report['apply']=move(st,roots,body,st.initial,1)
        report['apply']['sites']={i:sha(st.q[i,k],st.scale[i,k]) for i,k in KEYS}
    else:need(st.snapshot()[0]==st.initial,'unclean base')
    report['before']=live['root']
    rows=[]
    for j,duo in enumerate(tokens):
        pred=score_duo(m,Paths,params,duo)
        rows.append(pred)
        ps.say('evaluated',name,j+1,round(pred['elapsed_s'],3))
    isolated=[];separate_s=0.
    seqs,records,n=tokens[0]
    for pos in (0,len(records[0]['invocation'])):
        rec,z=observed(m,Paths,params,[seqs[pos]])
        isolated.append(int(z[0].argmax()))
        separate_s+=rec['elapsed_s']
    need(isolated==[r['argmax'][0] for r in rows[0]['records']],'prefill mismatch')
    report.update(isolated=isolated,separate_s=separate_s,batches=rows)
    if body is not None:
        _,report['undo']=move(st,roots,body,live,-1)
    after,_=st.snapshot()
    need(after==st.initial,'changed model')
    report.update(after=after['root'],elapsed_s=time.perf_counter()-started,rss_kib=ps.peak())
    write(OUT/(name+'.json'),report)
    return rows[0]['sha']

def gate(name):
    raw=subprocess.check_output([sys.executable,'-B','loop_judge.py',str(OUT),name])
    report=json.loads(raw)
    (OUT/f'check-{name}.json').write_bytes(raw)
    return report['tests']

def main():
    need(sys.argv[1:]==['--public-factors'],'requires data opt-in')
    start=time.perf_counter()
    from run import initialize,model,tokenizer,Paths,root
    from batches import PIN
    need(sha((root/'tokenizer.json').read_bytes())==PIN,'tokenizer')
    records=read('transcripts.json')
    checked=read('input.json')
    tokens=[batch(tokenizer,records[j:j+2]) for j in range(0,len(records),2)]
    need(checked['batches']==[dict(index=i,nodes=n,records=rows)
                          for i,(_,rows,n) in enumerate(tokens)],'unexpected prompts')
    for seqs,_,n in tokens:need(len(Paths(seqs).ids)==n,'nodes')
    roster=data.roster()
    pin,row=roster[5]
    need(pin['name']=='Chris0105/Inkling-2-Mini-AntiLoop-LoRA' and
         row['alpha']==row['rank']==32 and row['targets']==120,'teacher')
    m=initialize()
    st=grid.Lattice(m,data.union(roster))
    m.attention=ps.Attention(st)
    m.__class__=ps.install(model)
    need(st.initial['root']==read('base.json')['root'],'different start')
    load_s=time.perf_counter()-start
    manifest=read(root/'manifest.json')['tensors']
    params,source=data.read_public(pin,row,manifest)
    subset={k:v for k,v in params.items() if k not in KEYS}
    need(len(params)==120 and len(subset)==100,'factor counts')
    write(OUT/'start.json',dict(root=st.initial['root'],revision=pin['commit'],targets=len(params),
          source=source,model_load_s=load_s,elapsed_s=time.perf_counter()-start,
          torch=str(t.__version__),threads=t.get_num_threads(),
          codes=sum(v.nbytes for v in st.q.values()),scales=sum(v.nbytes for v in st.scale.values()),
          surviving_factor_bytes=sum(a.nbytes+b.nbytes for a,b in subset.values())))
    ref=score(m,Paths,st,'base',{},tokens)
    score(m,Paths,st,'teacher',params,tokens)
    if gate('positive')['positive']:
        score(m,Paths,st,'without',subset,tokens)
        if gate('site')['necessary']:
            t.set_num_threads(1)
            t.use_deterministic_algorithms(True)
            groups,roots,info=prepare(st,params,source['model']['sha256'])
            write(OUT/'fit.json',info)
            del params
            gc.collect()
            t.use_deterministic_algorithms(False)
            t.set_num_threads(6)
            for key in ARMS:
                score(m,Paths,st,key,subset,tokens,groups[key],roots)
    final=score_duo(m,Paths,{},tokens[0])
    clean,hash_s=st.snapshot()
    need(clean==st.initial and final['sha']==ref,'restart')
    write(OUT/'end.json',dict(root=clean['root'],sha=final['sha'],elapsed_s=time.perf_counter()-start,
          hash_s=hash_s,replay_s=final['elapsed_s'],rss_kib=ps.peak()))

if __name__=='__main__':main()
