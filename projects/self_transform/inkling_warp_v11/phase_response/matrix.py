"""Read only the seven specified BF16 projection matrices from the owner's checkpoint."""
from pathlib import Path
import os,json,sys,hashlib
PIN='ddc09c8c476cdecd9959c531842907f43f02a7c7db65f2e2fe6f3b522bcead17'
H,W=2304,3072
def matrix(site):
    if site not in (5,11,12,15,17,21,23):raise ValueError('site')
    path=Path(os.environ['MODEL'])
    raw=(path/'manifest.json').read_bytes()
    if hashlib.sha256(raw).hexdigest()!=PIN:raise ValueError('model pin')
    m=json.loads(raw)
    x=m['tensors'][f'model.layers.{site}.self_attn.o_proj.linear.weight']
    if x['shape']!=[H,W] or x['dtype']!='BF16':raise ValueError('projection')
    out=bytearray()
    for p in x.get('spans',[x]):
        shard=m['shards'][p.get('shardIndex',p.get('shard'))]
        with (path/shard['filename']).open('rb') as f:
            f.seek(p['offset'])
            out.extend(f.read(p['size']))
    if len(out)!=2*H*W:raise ValueError('missing bytes')
    return out

if __name__=='__main__':
    z=matrix(int(sys.argv[1]))
    print(hashlib.sha256(z).hexdigest(),file=sys.stderr)
    if sys.argv[2:]==['--pipe']:sys.stdout.buffer.write(z)
