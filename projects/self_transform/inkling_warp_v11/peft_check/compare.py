"""Check structure, rank, dimensions and costs. Never imports third-party code or reads payloads."""
from pathlib import Path
from hashlib import sha256
import json, math, re, sys

BASE='ddc09c8c476cdecd9959c531842907f43f02a7c7db65f2e2fe6f3b522bcead17'
def strict(pairs):
    d={}
    for k,v in pairs:
        if k in d:raise ValueError('duplicate key')
        d[k]=v
    return d
def read(data):return json.loads(data,object_pairs_hook=strict)
def check(ok,msg):
    if not ok:raise ValueError(msg)
def summarize(pin,cfg,head,base):
    conf=read(cfg)
    check(conf['peft_type']=='LORA' and conf['bias']=='none','nonstandard')
    for f in ['use_rslora','fan_in_fan_out','rank_pattern','alpha_pattern','use_dora','lora_bias','modules_to_save']:
        check(not conf.get(f),f)
    rank=conf['r']
    desc=read(head)
    desc.pop('__metadata__',None)
    pairs={}
    offset=0
    for name,row in sorted(desc.items(),key=lambda item:item[1]['data_offsets'][0]):
        start,end=row['data_offsets']
        check(offset==start and end-start==math.prod(row['shape'])*{'F32':4,'BF16':2}[row['dtype']],'offset')
        offset=end
        target,side=re.fullmatch(r'(.+)\.lora_([AB])\.weight',name).groups()
        pairs.setdefault(target,{})[side]=row['shape']
    check(offset+8+len(head)==pin['files']['adapter_model.safetensors']['size'],'size')
    groups={}
    for layer,pair in sorted(pairs.items()):
        a,b=pair['A'],pair['B']
        check(a[-2]==b[-1],'inner size')
        m=re.fullmatch(r'(?:base_model\.model\.model\.)?language_model\.layers\.(\d+)\.(.+)',layer)
        idx,module=(int(m[1]),m[2]) if m else (None,layer.removeprefix('base_model.model.'))
        key='model.layers.'+str(idx)+'.'+module+'.weight' if m else module+'.weight'
        match=(len(a)==len(b)==2 and a[0]==b[1]==rank and key in base and
               [b[0],a[1]]==base[key]['shape'] and base[key]['dtype']=='BF16')
        g=groups.setdefault(module,dict(A=a,B=b,layers=[],bf16_shape=match))
        check(g['A']==a and g['B']==b and g['bf16_shape']==match,'irregular module')
        g['layers'].append(idx)
    for g in groups.values():g['layers'].sort()
    attention=all(mod.startswith('self_attn.') for mod in groups)
    check(all(len(g['layers'])==len(set(g['layers'])) for g in groups.values()),'duplicate layers')
    sites=sum(len(g['layers']) for g in groups.values() if g['bf16_shape'])
    # Hypothetical overhead at all structurally matched matrices. No timing or parity inference.
    paired=[g for g in groups.values() if g['bf16_shape']]
    fp16=sum(2*len(g['layers'])*g['A'][1]*g['B'][0] for g in paired)
    scales=sum(4*len(g['layers'])*g['B'][0] for g in paired)
    uses=sum(3 if i is not None and 6<=i<=17 else 1 for g in paired for i in g['layers'])
    return dict(repo=pin['name'],commit=pin['commit'],base=conf.get('base_model_name_or_path'),rank=rank,alpha=conf['lora_alpha'],
        dtype=sorted(set(v['dtype'] for v in desc.values())),config_sha=sha256(cfg).hexdigest(),header_sha=sha256(head).hexdigest(),
        header_bytes=len(head),payload_bytes=offset,targets=len(pairs),mapped=sites,attention_only=attention,
        experts=any('mlp.experts' in key for key in groups),mapped_uses=uses,mapped_fp16_bytes=fp16,mapped_scale_bytes=scales,groups=groups)

def build(folder,manifest):
    raw=manifest.read_bytes()
    check(sha256(raw).hexdigest()==BASE,'manifest mismatch')
    base=read(raw)['tensors']
    pins=read(Path('pins.json').read_bytes())
    check([p['name'] for p in pins]==read(Path('models.json').read_bytes()),'roster')
    rows=[]
    for p in pins:
        path=folder/p['name']
        rows.append(summarize(p,(path/'adapter_config.json.json').read_bytes(),
                             (path/'adapter_model.safetensors.json').read_bytes(),base))
    return {'manifest':BASE,'rows':rows}
if __name__=='__main__':
    print(json.dumps(build(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
