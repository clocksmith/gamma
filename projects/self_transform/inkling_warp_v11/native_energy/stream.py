"""Stream two types of authenticated projections from a provisioned Inkling model."""
import sys,hashlib,os,json
from pathlib import Path

PIN='ddc09c8c476cdecd9959c531842907f43f02a7c7db65f2e2fe6f3b522bcead17'
SHAPES={'q':(3072,2304),'o':(2304,3072)}
def stream(group,layer):
    home=Path(os.environ['MODEL'])
    content=(home/'manifest.json').read_bytes()
    if hashlib.sha256(content).hexdigest()!=PIN or layer not in [17,23]:raise ValueError('model or site')
    m=json.loads(content)
    item=m['tensors'][f'model.layers.{layer}.self_attn.{group}_proj.linear.weight']
    if item['dtype']!='BF16' or tuple(item['shape'])!=SHAPES[group]:raise ValueError('array')
    data=bytearray()
    for p in item.get('spans',[item]):
        file=m['shards'][p.get('shardIndex',p.get('shard'))]['filename']
        with (home/file).open('rb') as f:
            f.seek(p['offset'])
            data.extend(f.read(p['size']))
    if len(data)!=14155776:raise ValueError('projection length')
    return data
if __name__=='__main__':
    for kind in ['o','q']:
        for site in (17,23):
            chunk=stream(kind,site)
            print(kind,site,hashlib.sha256(chunk).hexdigest(),file=sys.stderr)
            sys.stdout.buffer.write(chunk)
            del chunk
