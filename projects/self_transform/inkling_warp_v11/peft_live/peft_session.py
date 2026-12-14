"""Trace all eligible linear attention sites, leaving the pinned graph intact elsewhere."""
from collections import Counter
import gc, json, math, os, resource, sys, textwrap, time
from pathlib import Path
import torch as t
from public_data import roster,union,sites,eligible,read_public,digest,require,DENY,BLOB
import peft_grid as grid

NAMES=('q_proj.linear','k_proj.linear','v_proj.linear','o_proj.linear','o_proj.gate_proj',
       'k_proj.sconv.weight_proj','v_proj.sconv.weight_proj','relative_position_bias.linear','sink_proj')

def block_source(src):
    block=src[src.index('    def block('):src.index('    def hidden(')]
    for x,field,raw in (
        ('a','pre + "linear.weight"','a @ '),
        ('a','pre + "sconv.weight_proj.weight"','a @ '),
        ('q','"q_proj.linear.weight"','q @ '),
        ('q','rel + "linear.weight"','q @ '),
        ('q','"sink_proj.weight"','q @ '),
        ('q','"o_proj.gate_proj.weight"','q @ '),
        ('key','"o_proj.linear.weight"','key@')):
        needle=raw+'att('+field+').T'
        require(block.count(needle)==1,'graph mismatch '+needle)
        block=block.replace(needle,f'self.attention.read({x},i,"self_attn."+({field}))')
    return textwrap.dedent(block)

def install(api):
    methods={}
    exec(compile(block_source(api.src),'pinned-attention-read','exec'),vars(api),methods)
    class Instrumented(api.Model):
        block=methods['block']
    return Instrumented

class Attention:
    def __init__(self,st):
        self.st=st
        self.overlay={}
        self.count=Counter()
        self.peak=0

    def read(self,x,i,name):
        k=(i,name)
        if k not in self.st.q:
            require(k not in self.overlay,'overlay on unknown projection')
            return x@self.st.m.layers[i][name].T
        self.count[k]+=1
        # One temporary FP32 matrix. No cached copies survive a call.
        w=self.st.q[k].float()
        w.mul_(self.st.scale[k])
        self.peak=max(self.peak,w.nbytes)
        y=x@w.T
        del w
        if k in self.overlay:
            a,b=self.overlay[k]
            y.add_(((x@a.T)@b.T)*self.gain)
        return y

    def verify(self):
        expected=Counter({k:3 if 6<=k[0]<=17 else 1 for k in self.st.q})
        require(self.count==expected and self.overlay.keys()<=expected.keys(),'attention tap miscount')
        return dict(projections=len(self.count),uses=self.count.total(),
                    overlaid=sum(self.count[k] for k in self.overlay),view_bytes=self.peak)

def peak():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss

def summary(logits,initial,published=None):
    require(tuple(logits.shape)==(16,200058) and bool(t.isfinite(logits).all()),'logit panel')
    report=dict(sha=digest(grid.bytes_of(logits)),top=logits.argmax(1).tolist(),
                yes=logits[:,146946].tolist(),no=logits[:,145914].tolist())
    for key,reference in (('q16',initial),('published',published)):
        if reference is not None:
            err=(logits-reference).double()
            report[key+'_max'] = err.abs().amax(1).tolist()
            report[key+'_rmse'] = err.square().mean(1).sqrt().tolist()
    return report

def evaluate(m,tree,base=None,reference=None,overlay=None,gain=1.):
    if hasattr(m,'attention'):
        m.attention.count.clear()
        m.attention.overlay=overlay or {}
        m.attention.gain=gain
    m.active=[]
    m.dist=tree.dist
    m.conv=tree.conv
    start=time.perf_counter()
    h=m.hidden(tree.ids)[tree.ends]
    t1=time.perf_counter()
    z=m.logits(h).contiguous()
    t2=time.perf_counter()
    result=summary(z,base,reference)
    result.update(model_s=t1-start,head_s=t2-t1,rss_kib=peak())
    if hasattr(m,'attention'):
        result.update(m.attention.verify())
        m.attention.overlay={}
    return z,result

def say(*s):
    print(*s,'rss',peak(),'KiB',time.strftime('%H:%M:%S',time.gmtime()),file=sys.stderr,flush=True)

def record(path,rec):
    with Path(path).open('x') as f:
        json.dump(rec,f,sort_keys=True,indent=2,allow_nan=False)
        f.write('\n')

def adapter(m,st,tree,base,pin,row,manifest):
    if not eligible(row):
        return dict(status='excluded',reason=DENY)
    try:
        factors,receipt=read_public(pin,row,manifest)
    except (IOError,ValueError) as exc:
        return dict(status='unavailable' if isinstance(exc,IOError) else 'invalid',reason=str(exc)[:100])
    say('loaded',pin['name'],receipt['model']['bytes'])
    spec=sites(row)
    root=st.initial['root']
    gain=row['alpha']/row['rank']
    result=dict(status='tested',files=receipt,gain=gain)
    require(not st.installed and set(factors)==set(spec),'bad starting state')
    published,result['published']=evaluate(m,tree,base,overlay=factors,gain=gain)
    say('published')
    mark=time.perf_counter()
    packet=grid.encode(factors,gain,st.scale,root)
    result.update(encode_s=time.perf_counter()-mark,packet_size=len(packet),packet_sha=digest(packet))
    coded=grid.decode(packet,spec,row['rank'],root)
    before=grid.floating(coded,st.scale)
    z,result['compressed']=evaluate(m,tree,base,published,before)
    del z,before
    mark=time.perf_counter()
    result.update(distance=grid.distances(factors,gain,coded,st.scale))
    result['distance_s']=time.perf_counter()-mark
    del coded
    say('compressed')
    for arm in ('direct','compact'):
        meta=result[arm]={}
        if arm=='compact':
            del factors
            gc.collect()
        for phase,sign in (('apply',1),('undo',-1)):
            start=time.perf_counter()
            values=grid.decode(packet,spec,row['rank'],root) if arm=='compact' else factors
            ready=time.perf_counter()
            identity=result['packet_sha'] if arm=='compact' else pin['files'][BLOB]['sha256']
            outcome=st.move(values,None if arm=='compact' else gain,sign,identity)
            del values
            meta[phase]=dict(**outcome,decode_s=ready-start,total_s=time.perf_counter()-start)
            say(arm,phase,'overflows',outcome['overflows'])
            if outcome['overflows']:
                break
            if phase=='apply':
                z,meta['evaluation']=evaluate(m,tree,base,published)
                del z
        require(st.installed is None,'failed unwind')
    result['rss_kib']=peak()
    return result

def main():
    require(sys.argv[1:]==['--public-factors'],'pass --public-factors to use the pinned files in memory')
    from run import root,model,initialize,Paths,tokenizer
    from batches import message,PIN
    require(digest((root/'tokenizer.json').read_bytes())==PIN,'tokenizer')
    manifest=json.loads((root/'manifest.json').read_text())['tensors']
    records=roster()
    shapes=union(records)
    require(set('self_attn.'+k+'.weight' for k in NAMES)==set(n for i,n in shapes),'target paths')
    questions=json.loads(Path('retain.json').read_text())
    require([r['id'] for r in questions]==[f'keep-{i:02d}' for i in range(16)],'question roster')
    seqs=[tokenizer.encode(message('Answer the factual question.',r['text'])).ids for r in questions]
    tree=Paths(seqs)
    started=time.perf_counter()
    m=initialize()
    info=dict(setup_s=time.perf_counter()-started,tokens=tree.total,paths=len(tree.ids),threads=t.get_num_threads(),
              token_sha=digest(json.dumps(seqs).encode()),torch=t.__version__,version=sys.version)
    raw,info['native']=evaluate(m,tree)
    say('native')
    start=time.perf_counter()
    st=grid.Lattice(m,shapes)
    m.attention=Attention(st)
    m.__class__=install(model)
    info.update(conversion_s=time.perf_counter()-start,code_bytes=sum(x.nbytes for x in st.q.values()),
                scale_bytes=sum(x.nbytes for x in st.scale.values()),initial=st.initial,initial_hash_s=st.initial_hash_s,
                projection=st.ledger,tile_rows=grid.SIZE,max_tile_entries=max(min(grid.SIZE,h)*w for h,w in shapes.values()))
    base,info['base']=evaluate(m,tree,raw)
    for kind in ('rmse','max'):
        info['base']['native_'+kind]=info['base'].pop('q16_'+kind)
    del raw
    record('receipts/start.json',info)
    say('q16')
    for j,(pin,row) in enumerate(records,1):
        result=adapter(m,st,tree,base,pin,row,manifest)
        result.update(name=pin['name'],commit=pin['commit'],index=j)
        record(f'receipts/item-{j:02d}.json',result)
        say('done',j,result['status'])
        del result
        gc.collect()
    state,seconds=st.snapshot()
    require(state==st.initial and not st.installed,'unclean end')
    z,final=evaluate(m,tree,base)
    require(t.equal(z,base) and final['sha']==info['base']['sha'],'final logit replay')
    record('receipts/end.json',dict(state=state,check_s=seconds,restored=final,
                                   rss_kib=peak(),wall_s=time.perf_counter()-started))
    say('complete')

if __name__=='__main__':
    main()
