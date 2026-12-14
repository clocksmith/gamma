"""Strict adapter data reader. Network access is opt-in and never creates weight files."""
from __future__ import annotations
import hashlib, http.client, json, re, struct, time, urllib.error, urllib.request
from pathlib import Path
import torch
import compare

BLOB = 'adapter_model.safetensors'
CONFIG = 'adapter_config.json'
DENY = 'unsupported non-attention targets'
def require(ok, message):
    if not ok:
        raise ValueError(message)

def digest(buf):
    return hashlib.sha256(buf).hexdigest()

def roster(path=Path('.')):
    pins = compare.read((path / 'pins.json').read_bytes())
    known = compare.read((path / 'results.json').read_bytes())
    require(known['manifest'] == compare.BASE and len(pins)==11, 'manifest or roster')
    pairs = list(zip(pins,known['rows'],strict=True))
    for pin,row in pairs:
        require((row['repo'],row['commit']) == (pin['name'],pin['commit']), 'revision mismatch')
    require([eligible(row) for _,row in pairs] == [True]*9+[False,False], 'admission changed')
    return pairs

def eligible(row):
    return (row['attention_only'] and not row['experts'] and row['mapped']==row['targets']
            and row['rank'] in (16,32,64) and all(k.startswith('self_attn.') and v['bf16_shape']
            for k,v in row['groups'].items()))

def sites(row):
    require(eligible(row), DENY)
    pairs = {(i,k+'.weight'):(v['B'][0],v['A'][1]) for k,v in row['groups'].items() for i in v['layers']}
    require(len(pairs)==row['targets'], 'matrix count')
    require(sum(3 if 6<=i<=17 else 1 for i,k in pairs)==row['mapped_uses'], 'pass count')
    return dict(sorted(pairs.items()))

def union(records):
    common={}
    for pin,row in records:
        if eligible(row):
            for key,shape in sites(row).items():
                require(common.setdefault(key,shape)==shape, 'incompatible bases')
    return dict(sorted(common.items()))

def request(pin, key, expected):
    require(key in (CONFIG,BLOB), 'unknown object')
    size = pin['files'][key]['size']
    require(0<size<150_000_000, 'inadmissible object size')
    base='https://huggingface.co/'+pin['name']
    method='raw' if key==CONFIG else 'resolve'
    url=f"{base}/{method}/{pin['commit']}/{key}"
    start=time.perf_counter()
    for trial in range(3):
        try:
            # No implicit hub credentials, no model provider or Python code from a repository.
            req=urllib.request.Request(url,headers={'Accept-Encoding':'identity'})
            with urllib.request.urlopen(req,timeout=90) as f:
                require(f.status==200 and f.geturl().startswith('https://'), 'invalid response')
                buf=bytearray(size)
                require(f.readinto(buf)==size and not f.read(1), 'truncated object')
            require(digest(buf)==expected,'file SHA-256')
            return buf,{'bytes':len(buf),'sha256':expected,'attempts':trial+1,'s':time.perf_counter()-start}
        except (OSError,urllib.error.URLError,http.client.HTTPException) as exc:
            if trial==2:
                raise IOError(type(exc).__name__) from None

def validate(pin,row,base,cfg,raw):
    require(eligible(row),DENY)
    require(digest(cfg)==row['config_sha'] and digest(raw)==pin['files'][BLOB]['sha256'], 'object integrity')
    require(len(raw)==pin['files'][BLOB]['size'], 'object size')
    n=struct.unpack_from('<Q',raw)[0]
    require(n==row['header_bytes'] and 0<n<=2**21 and n+8<len(raw), 'header size')
    head=raw[8:8+n]
    require(digest(head)==row['header_sha'],'header integrity')
    require(compare.summarize(pin,cfg,head,base)==row,'target or scaling mismatch')
    keys=sites(row)
    found={}
    for name,info in compare.read(head).items():
        if name=='__metadata__':
            continue
        m=re.fullmatch(r'(?:base_model\.model\.model\.)?language_model\.layers\.(\d+)\.(self_attn\..+)\.lora_([AB])\.weight',name)
        require(m is not None,'target path')
        i,k,side=m.groups()
        key=(int(i),k+'.weight')
        require(key in keys and side not in found.setdefault(key,{}),'unknown or duplicate factor')
        lo,hi=info['data_offsets']
        dtype={'F32':torch.float32,'BF16':torch.bfloat16}[info['dtype']]
        x=torch.frombuffer(memoryview(raw)[8+n+lo:8+n+hi],dtype=dtype).reshape(info['shape']).float()
        require(bool(torch.isfinite(x).all()),'nonfinite factor')
        found[key][side]=x
    require(set(found)==set(keys) and all(set(v)=={'A','B'} for v in found.values()),'incomplete adapter')
    return {k:(found[k]['A'],found[k]['B']) for k in keys}

def read_public(pin,row,base):
    require(eligible(row),DENY)
    cfg,cmeta=request(pin,CONFIG,row['config_sha'])
    raw,rmeta=request(pin,BLOB,pin['files'][BLOB]['sha256'])
    start=time.perf_counter()
    pairs=validate(pin,row,base,cfg,raw)
    sec=time.perf_counter()-start
    return pairs,{'config':cmeta,'model':rmeta,'parse_s':sec,
                  'decoded_bytes':sum(a.nbytes+b.nbytes for a,b in pairs.values())}
