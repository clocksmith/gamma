"""Run the pinned block, layer-23 masks, gradients and solver on generated CPU arrays."""
from pathlib import Path
from types import SimpleNamespace
import torch as t
import numpy as np
import tempfile,json,time
import query_audit as audit
import query_train as x
import query_window as w
import query_fit as fit
import qr

def load_file(base,name):
    here=Path(name)
    return (here if here.exists() else Path('../../'+base)/name).read_text()

def source():
    # Execute the exact source-rewriting assignments without importing the
    # checkpoint loader or the native expert library.
    api=SimpleNamespace(t=t,Model=object)
    raw=load_file('inkling_cpu_v1','cpu.py')
    start=raw.index('def rms(')
    end=raw.index('def conv(')
    exec(raw[start:end],vars(api))
    rewrite=load_file('inkling_warp_v10','build.py')
    steps=rewrite[rewrite.index('        key=heads'):rewrite.index('"""+src[end:]')]
    first=raw.index('        attn = (heads *')
    end=raw.index('        a = conv(attn,',first)
    api.src=(raw[:first]+steps+raw[end:]).replace('dist = t.arange(n)[:, None] - t.arange(n)[None, :]','dist = self.dist')
    api.src=api.src.replace('conv(','self.conv(').replace('def self.conv(','def conv(')
    run=load_file('inkling_warp_v10','run.py')
    table={'t':t}
    exec(run[run.index('class Paths:'):run.index('def initialize')],table)
    return api,table['Paths']

def model(api):
    m=w.install(api)()
    state=dict()
    m.layers={23:state}
    def matrix(h,q=2304):return t.randn(h,q)/q**.5
    state['attention_input.query']=t.randn(3,2304)
    state['mlp_input.query']=t.randn(2304)
    for letter in 'qkv':
        state[letter+'_input_layernorm.weight']=t.ones(2304)
        if letter!='q':
            state['self_attn.'+letter+'_proj.linear.weight']=matrix(1024)
            state['self_attn.'+letter+'_proj.sconv.weight_proj.weight']=matrix(32)
            state['self_attn.'+letter+'_proj.sconv.static_weight']=t.randn(4,1024)
    state[qr.SITE]=matrix(3072).bfloat16().float()
    state['self_attn.q_proj.norm.scale']=t.ones(24,128)
    state['self_attn.relative_position_bias.linear.weight']=matrix(24*16)
    state['self_attn.relative_position_bias.norm.scale']=t.ones(24,16)
    state['self_attn.relative_position_bias.proj']=matrix(16,128)
    state['self_attn.sink_proj.weight']=matrix(24)
    state['self_attn.o_proj.gate_proj.weight']=matrix(3072)
    state['self_attn.o_proj.linear.weight']=matrix(2304,3072)
    state['post_attention_layernorm.weight']=t.randn(2304)
    for name in ('attention','mlp'):
        state['post_'+name+'_convolution.conv1d.weight']=t.randn(2304,1,4)*.1
    m.d={'model.layers.23.'+qr.SITE:state[qr.SITE],'model.final_input.query':t.randn(2304),
         'model.norm.weight':t.randn(2304)}
    m.moe=lambda a,*xs:t.sin(a)
    m.head=t.randn(2,2304)/48
    return m

def batch(api,Paths,offset,count=12):
    seqs=[[1,2,3,4,5,6,7,8,9,i//2,31,i] for i in range(count)]
    p=Paths(seqs)
    h=t.randn(len(p.ids),2304)
    states=[t.randn_like(h) for _ in range(2)]
    def fresh(m,active):
        m.active=active;m.dist=p.dist;m.conv=p.conv
        result=m.block(23,h,states,None)
        return w.tail.score(w.tail.finish(api,m,states,result)[p.ends],m.head)
    p.margins=fresh
    return [dict(gold='YES' if j%2 else 'NO',id=f'{offset}-{j}') for j in range(len(seqs))],p

@t.no_grad()
def main():
    t.manual_seed(9163)
    t.set_num_threads(2)
    api,Paths=source()
    m=model(api)
    state=qr.Query(m)
    train=[batch(api,Paths,i) for i in range(4)]
    records=[]
    def emit(event,**fields):
        records.append(dict(event=event,**fields))
        json.dumps(records[-1],allow_nan=False)
    start=time.monotonic()
    group=x.GROUPS[0]
    emit('loaded',threads=6)
    emit('start',group=group,order=list(x.MODES),others=list(audit.Q16),base=state.base,compute=state.compute,
         code_bytes=state.q.nbytes,scale_bytes=state.scale.nbytes,view_bytes=state.view.nbytes)
    cache=w.capture(api,m,train,emit)
    full,small,y=cache
    z,g,proj=small.scores(api,m,grad=True)
    jac=fit.angular_jacobian(proj,g)
    with t.enable_grad():
        u=t.zeros(qr.PAIRS,requires_grad=True)
        ref=t.autograd.grad((w.alter(proj.flatten(0,1),None,('angles',u))*g.flatten(0,1)).sum(),u)[0]
        t.testing.assert_close(ref,jac.sum(0).float(),rtol=5e-5,atol=1e-6)
    tab=fit.table(state,small.q,g)
    trial=np.random.default_rng(99).integers(0,3,qr.PAIRS)
    blob=qr.packet(state.base,trial)
    clean=m.layers[23][qr.SITE].clone()  # Synthetic test oracle only.
    state.move(blob)
    actual=(small.q.double()@(m.layers[23][qr.SITE].double()-clean.double()).T*g.double()).sum((1,2))
    state.move(blob,True)
    pred=tab[:,t.arange(qr.PAIRS),trial].sum(1)
    t.testing.assert_close(actual,pred,rtol=1e-3,atol=1e-5)
    with tempfile.TemporaryDirectory() as folder:
        dest=Path(folder)/group
        dest.mkdir()
        manifest={}
        for mode in x.MODES:
            manifest[mode]=x.fit(api,state,cache,mode,dest,emit)
            payload=(dest/(mode+'.bin')).read_bytes()
            setting=x.decode(mode,payload,state)
            if mode=='integer':state.move(payload)
            w.tail.compare(t.tensor(x.read(m,train,setting)),t.tensor(records[-1]['scores']))
            if mode=='integer':state.move(payload,True)
        (dest/'locked.json').write_text(json.dumps(manifest))
        emit('locked',sha=qr.sha((dest/'locked.json').read_bytes()),seconds=time.monotonic()-start,
             **x.fidelity(state,(dest/'integer.bin').read_bytes()))
        dev=[batch(api,Paths,j,8) for j in range(4)]
        keep=[batch(api,Paths,j,8) for j in range(2)]
        for i,row in enumerate(x.flatten(keep)):row['id']=f'keep-{i:02d}'
        x.evaluate(m,state,list(x.MODES),dev,keep,dest,emit)
        emit('done',group=group,roots=state.hashes(),others=list(audit.Q16),seconds=time.monotonic()-start)
        root=Path(folder)
        for r in records:r['rss_kib']=1
        (root/(group+'.trace.jsonl')).write_text(''.join(json.dumps(v)+chr(10) for v in records))
        with (dest/'fits.jsonl').open('w') as shapes,(dest/'results.jsonl').open('w') as results:
            x.save(shapes,group,'qbase','fit',x.flatten(train),w.full_scores(api,m,full).tolist())
            for r in records:
                if r['event']=='endpoint':
                    x.save(shapes,group,r['arm'],'fit',x.flatten(train),r['scores'])
                if r['event']=='evaluation':
                    x.save(results,group,r['arm'],'val',x.flatten(dev),r['val'])
                    x.save(results,group,r['arm'],'keep',x.flatten(keep),r['keep'])
        inp={group:dict(fit=x.flatten(train),val=x.flatten(dev))}
        pins=dict(base=dict(codes=state.base,compute=state.compute))
        audit.trace(group,root,inp,pins)
        b=dest/'integer.bin'
        b.write_bytes(b.read_bytes()[:-1])
        try:audit.trace(group,root,inp,pins)
        except ValueError:pass
        else:raise AssertionError('accepted damaged file')
    assert sum(e['event']=='update' for e in records)==75
    print('PASS synthetic 48-case query derivatives, 75 updates, all endpoint comparisons, fresh replay')
if __name__=='__main__':main()
