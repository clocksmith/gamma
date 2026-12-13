"""Single file check before any forward pass. Reads no task data."""
import json,hashlib,os
from pathlib import Path
import numpy as np

def digest(*b):
    f=hashlib.sha256()
    for x in b:f.update(x)
    return f.hexdigest()

def array(directory):
    buf=(directory/'manifest.json').read_bytes()
    assert digest(buf)=='ddc09c8c476cdecd9959c531842907f43f02a7c7db65f2e2fe6f3b522bcead17'
    info=json.loads(buf)
    meta=info['tensors']['model.layers.23.self_attn.q_proj.linear.weight']
    assert meta['shape']==[3072,2304] and meta['dtype']=='BF16'
    b=bytearray()
    for segment in meta.get('spans',[meta]):
        index=segment['shardIndex'] if 'shardIndex' in segment else segment['shard']
        with open(directory/info['shards'][index]['filename'],'rb') as fp:
            fp.seek(segment['offset'])
            block=fp.read(segment['size'])
            assert len(block)==segment['size']
            b.extend(block)
    assert len(b)==meta['size']==3072*2304*2
    return (np.frombuffer(b,'<u2').astype('<u4')<<16).view('<f4').reshape(3072,2304)

def make(w):
    half=w.astype('<f2')
    units=np.ldexp(half.astype('f8'),24).astype('i8').reshape(1536,2,2304)
    peak=np.abs(units).max((1,2),keepdims=True)
    assert int(peak.min())>0
    scale=(peak/2**38).astype('<f4')
    # Use exact integer division before evaluating the Q16 grid hash.
    code=((2*16384*units+peak)//(2*peak)).astype('<i2')
    view=code.astype('<f4')*scale
    return code,scale,dict(raw=digest(w),half=digest(half),codes=digest(code,scale),
                           compute=digest(view),rounding_changes=int(np.sum(half.astype('f4')!=w)),
                           pair_changes=int(np.sum(view.reshape(w.shape)!=w)))

def lift(q,j):
    assert q.dtype==np.dtype('<i2') and q.shape==(1536,2,2304)
    def nearest(x,k):
        return np.sign(x)*((np.abs(x)*2+k)//(2*k))
    x=q[:,0].astype('i4')
    y=q[:,1].astype('i4')
    for dest,other,coef,den in ((x,y,-1,16),(y,x,32,257),(x,y,-1,16)):
        dest+=nearest(coef*j*other,den)
        assert dest.min()>=-32768 and dest.max()<=32767
    return np.stack((x,y),1).astype('<i2')

def main(directory):
    q,s,result=make(array(directory))
    assert q.max()<=16384 and q.min()>=-16384
    # Every independent action on every row pair is tested in both directions.
    trials={}
    for j in (-1,0,1):
        change=lift(q,j)
        assert np.array_equal(lift(change,-j),q)
        trials[str(j)]=dict(codes=digest(change,s),compute=digest(change.astype('<f4')*s),
                            changed=int(np.sum(change!=q)),minimum=int(change.min()),maximum=int(change.max()))
    return dict(base=result,instructions=trials)

if __name__=='__main__':
    print(json.dumps(main(Path(os.environ['MODEL'])),indent=2))
