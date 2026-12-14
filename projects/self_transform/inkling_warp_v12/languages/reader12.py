"""Frozen public data parser for two specific complete Inkling adapters."""
from __future__ import annotations
import hashlib,sys,mmap,struct,time,math,json
from pathlib import Path

ATTENTION={
    'wq_du':('q_proj.linear',2304,3072),
    'wk_dv':('k_proj.linear',2304,1024),
    'wv_dv':('v_proj.linear',2304,1024),
    'wo_ud':('o_proj.linear',3072,2304),
    'wr_du':('relative_position_bias.linear',2304,384),
    'gate_attn':('o_proj.gate_proj',2304,3072)
}
EXPERTS={'w1':('gate_proj',2304,1152),'w3':('up_proj',2304,1152),'w2':('down_proj',1152,2304)}
NHEAD=200058
PAD=201024
R=32


def require(v,why):
    if not v:raise ValueError(why)


def unique(pairs):
    obj=dict(pairs)
    require(len(obj)==len(pairs),'duplicate metadata')
    return obj


def read(b):
    return json.loads(b,object_pairs_hook=unique)


def sha(buf):return hashlib.sha256(buf).hexdigest()


def pins():
    return read(Path('languages.json').read_bytes())


def shapes(label):
    require(label in ('hemlang','aag1091'),'unknown label')
    explicit=label=='hemlang'
    stem=('base_model.model.' if explicit else '')+'language_model.'
    for i in range(24):
        prefix=stem+f'layers.{i}.'
        for name,(role,x,y) in ATTENTION.items():
            yield (i,'self_attn.'+role+'.weight'),prefix+'attn.'+name,(R,x),(y,R)
        for name,(role,x,y) in EXPERTS.items():
            root=prefix+'mlp.experts.'
            if explicit:
                for e in range(128):
                    yield (i,role,e),root+str(e)+'.'+role,(R,x),(y,R)
            else:
                yield (i,role,None),root+name,(128 if name=='w2' else 1,R,x),(1 if name=='w2' else 128,y,R)
    yield 'head',stem+'lm_head',(R,2304),(PAD,R)


def describe(config,head,q):
    require(sha(config)==q['config'] and sha(head)==q['header'],'file identity')
    c=read(config)
    require(c['peft_type']=='LORA' and c['base_model_name_or_path']=='thinkingmachines/Inkling-2-Mini'
            and c['bias']=='none' and c['r']==c['lora_alpha']==R and not c['fan_in_fan_out'] and
            not any(c.get(k) for k in ('rank_pattern','alpha_pattern','modules_to_save',
                    'lora_bias','use_dora','use_rslora','exclude_modules','target_parameters')),'adapter semantics')
    require(len(head)==int.from_bytes(head[:8],'little')+8,'length')
    raw=read(head[8:])
    meta=raw.pop('__metadata__',{})
    pairs={}
    regions=[]
    by={}
    for k,key,x,y in shapes(q['label']):
        t='vocabulary' if k=='head' else 'experts' if len(k)==3 else 'attention'
        group=by.setdefault(t,dict(pairs=0,bytes=0))
        group['pairs']+=1
        seen=[]
        for suffix,expect in zip(('A','B'),(x,y),strict=True):
            obj=raw.pop(key+'.lora_'+suffix+'.weight')
            a,b=obj['data_offsets']
            require(obj['dtype']=='F32' and tuple(obj['shape'])==expect and a>=0 and
                    b-a==4*math.prod(expect),'data window')
            group['bytes']+=b-a
            regions.append((a,b))
            seen.append((len(head)+a,expect))
        pairs[k]=seen
    require(not raw,'unexpected weights')
    end=0
    for lo,hi in sorted(regions):
        require(lo==end and hi>lo,'disjoint coverage')
        end=hi
    require(end+len(head)==q['size'],'payload coverage')
    return pairs,dict(adapter=q['name'],commit=q['commit'],sha=q['sha'],size=q['size'],
          header_bytes=len(head),payload_bytes=end,metadata=meta,groups=by,rank=R,alpha=R,
          pairs=len(pairs),tensors=len(regions),ignored_logits=PAD-NHEAD)


def inventory(p):
    folder=Path(p)
    return {q['label']:describe((folder/(q['label']+'.config')).read_bytes(),
            (folder/(q['label']+'.header')).read_bytes(),q)[1] for q in pins()}


def load(folder,q):
    """Copy bounded whole arrays for aligned computation. The file map closes before first inference."""
    import numpy as np
    import torch as t
    tick=time.perf_counter()
    p=Path(folder)
    label=q['label']
    config=(p/(label+'.config')).read_bytes()
    path=p/(label+'.safetensors')
    require(path.stat().st_size==q['size'],'size')
    with path.open('rb') as f:
        require(hashlib.file_digest(f,'sha256').hexdigest()==q['sha'],'pinned data')
        f.seek(0)
        word=f.read(8)
        n=int.from_bytes(word,'little')
        require(0<n<=4000000,'header limit')
        pairs,report=describe(config,word+f.read(n),q)
        require(report==read(Path('inventory.json').read_bytes())[label],'inventory')
        attention={}
        expert={}
        top=None
        with mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ) as file:
            def fetch(desc,dest=None):
                offset,shape=desc
                a=np.ndarray(shape,'<f4',buffer=file,offset=offset)
                if dest is None:return t.from_numpy(a.copy(order='C'))
                require(tuple(dest.shape)==shape,'layout')
                np.copyto(dest.numpy(),a)
            for k,d in pairs.items():
                if k=='head':
                    top=tuple(fetch(z) for z in d)
                elif len(k)==2:attention[k]=tuple(fetch(z) for z in d)
                else:
                    layer,name,e=k
                    target=expert.setdefault(layer,{})
                    if e is None:target[name]=tuple(fetch(z) for z in d)
                    else:
                        if e==0:target[name]=tuple(t.empty(128,*z[1]) for z in d)
                        for i,z in enumerate(d):fetch(z,target[name][i][e])
    require(len(attention)==144 and len(expert)==24 and top and all(len(v)==3 for v in expert.values()),'layers')
    tensors=[x for pair in attention.values() for x in pair]+list(top)
    tensors.extend(x for v in expert.values() for pair in v.values() for x in pair)
    require(sum(x.nbytes for x in tensors)==report['payload_bytes'],'live charge')
    for x in tensors:
        require(x.device.type=='cpu' and x.is_contiguous() and x.dtype==t.float32 and bool(t.isfinite(x).all()),
                'factor values')
    report.update(load_s=time.perf_counter()-tick,shape_bytes=sum(x.nbytes for x in tensors),
        head_rows=PAD,usable_rows=NHEAD,extra_norm=float(top[1][NHEAD:].double().norm()),
        usable_norm=float(top[1][:NHEAD].double().norm()),storage_count=len(tensors))
    return attention,expert,top,report


if __name__=='__main__':
    require(len(sys.argv)==2,'raw directory')
    print(json.dumps(inventory(sys.argv[1]),indent=1,sort_keys=True))
