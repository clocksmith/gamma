"""Provisioned projection stream in the exact AntiLoop adapter order."""
import hashlib,os,json,sys
from pathlib import Path

PIN='ddc09c8c476cdecd9959c531842907f43f02a7c7db65f2e2fe6f3b522bcead17'
NAMES=('k_proj.linear','o_proj.gate_proj','o_proj.linear','q_proj.linear','v_proj.linear')
def keys():
    for s in range(24):
        for k in NAMES:yield s,'self_attn.'+k+'.weight'
def label(k):return 'model.layers.'+str(k[0])+'.'+k[1]
def provisioned():
    path=Path(os.environ['MODEL'])
    manifest=(path/'manifest.json').read_bytes()
    if hashlib.sha256(manifest).hexdigest()!=PIN:raise ValueError('manifest')
    m=json.loads(manifest)
    for key in keys():
        info=m['tensors'][label(key)]
        if info['dtype']!='BF16':raise ValueError('unsupported format')
        out=bytearray()
        for p in info.get('spans',[info]):
            sh=m['shards'][p.get('shardIndex',p.get('shard'))]
            with (path/sh['filename']).open('rb') as f:
                f.seek(p['offset'])
                out.extend(f.read(p['size']))
        if len(out)!=2*info['shape'][0]*info['shape'][1]:raise ValueError('missing data')
        yield out
        del out
if __name__=='__main__':
    for a in provisioned():sys.stdout.buffer.write(a)
