"""Exercise the pinned loading code with a sparse, explicitly synthetic manifest.
This is a test double for file layout, never an answer or model quality result.
"""
import json,hashlib,tempfile,types,os
from pathlib import Path
import numpy as np
import torch as t
import read_sites as rs
from product import H,W,require,SITES


def digest(q):return hashlib.sha256(q).hexdigest()


def fake_api(source):
    program=Path(source).read_bytes()
    require(digest(program)==rs.MODEL_SOURCE,'pinned scaffolding')
    text=program.decode()
    # Only the text-to-text transformation. The generated model class is not run.
    code=text[text.index("src=Path('cpu.py')"):text.index('exec(compile')]
    env=vars(types.SimpleNamespace())
    env.update(Path=Path,t=t,hashlib=hashlib,json=json,guard=lambda x:None)
    exec(compile(code,'construct-source','exec'),env)
    api=types.SimpleNamespace(**env)
    require('self.mapped=0' in api.src,'mapped edits')
    return api


def fill(root):
    files=[dict(filename=str(i)) for i in range(282)]
    slots={}
    for key,i in rs.TARGET.items():
        n=H*W*2
        a=n//2+2*i
        spans=[dict(shard=2*i,offset=18,size=a),dict(shard=2*i+1,offset=9,size=n-a)]
        for j,p in enumerate(spans):
            with (root/str(p['shard'])).open('xb') as f:
                f.seek(p['offset'])
                f.write((i+1+j).to_bytes(2,'little'))
                f.seek(p['offset']+p['size']-2)
                f.write((20+i+j).to_bytes(2,'little'))
        slots[key]=dict(dtype='BF16',shape=[H,W],size=n,spans=spans)
    # 819 extra two-word fields. The normal loader must still promote these.
    for j in range(819):
        slots['model.layers.1.check'+str(j)]=dict(dtype='BF16',shape=[2],size=4,shard=6,offset=0)
    (root/'6').write_bytes(bytes.fromhex('803f00bf'))
    raw=dict(shards=files,tensors=slots)
    data=json.dumps(raw,sort_keys=True).encode()
    (root/'manifest.json').write_bytes(data)
    (root/'verified.json').write_text(json.dumps(dict(sha=digest(data),blake3=True,shards=282)))
    return raw,digest(data)


def test(api,folder):
    meta,api.PIN=fill(folder)
    require(rs.sources(meta)==list(range(6)),'coverage')
    check=meta['tensors']['model.layers.1.check1']
    check.update(shard=1,dtype='U8')
    try:rs.sources(meta)
    except ValueError:pass
    else:raise AssertionError('shared shard accepted')
    check.update(shard=6,dtype='BF16')
    x=np.empty((3,H,W),dtype='<u2')
    m=types.SimpleNamespace()
    start=Path.cwd()
    os.chdir(folder)
    try:rs.constructor(api,x)(m,folder)
    finally:os.chdir(start)
    rs.verify_target(m,x)
    require(len(m.layers[1])==819 and all(v.tolist()==[1.,-.5] for v in m.d.values()),'other tensors')
    for j,w in enumerate(x):
        middle=H*W//2+j
        require(np.count_nonzero(w)==4 and
          w.flat[[0,middle-1,middle,H*W-1]].tolist()==[j+1,j+20,j+2,j+21],'partial reads')
    m.dist=m.conv=None
    m.active=[]
    m.attention=rs.Projection(m,x)
    t.set_grad_enabled(False)
    q=m.attention
    q.activate()
    q.busy=True
    for i in (11,17,11,17,11,17,23):
        z=q.read(t.ones((1,W)),i,rs.bp.O)
        require(z.shape==(1,H) and bool(t.isfinite(z).all()),'projection')
    q.verify()
    try:q.activate(True)
    except ValueError:pass
    else:raise AssertionError('activation inside a forward call')
    q.busy=False
    require(q.stats()['steps']==1,'statistics')
    print('Synthetic loader verified three split projections, 819 unaffected tensors, shared-shard refusal and seven taps.')


if __name__=='__main__':
    driver=fake_api('model.py')
    with tempfile.TemporaryDirectory() as d:test(driver,Path(d).resolve())
