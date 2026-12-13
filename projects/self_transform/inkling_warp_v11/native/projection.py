"""Isolated file-backed arithmetic, no model instance, examples or logits."""
import sys,os,resource,math,json,hashlib,ctypes as c
from pathlib import Path
ROOT=Path(os.environ['MODEL'])
SITES=(11,17,23)
TASKS=('intake','appeal','release')
H,W=2304,3072
size=2*H*W
nbytes=(H+W)*4*4
def sha(x):return hashlib.sha256(x).hexdigest()
lib=c.CDLL('./displacements.so')
lib.convert.argtypes=[c.c_void_p]
lib.move.argtypes=[c.c_void_p,c.c_void_p,c.c_int]
lib.compare.argtypes=[c.c_void_p,c.c_void_p,c.c_void_p]
def load(meta,site):
    q=meta['tensors'][f'model.layers.{site}.self_attn.o_proj.linear.weight']
    assert q['shape']==[H,W] and q['size']==size and q['dtype']=='BF16'
    a=bytearray(size)
    buf=memoryview(a)
    count=0
    for part in q.get('spans',[q]):
        file=meta['shards'][part.get('shardIndex',part.get('shard'))]['filename']
        with (ROOT/file).open('rb',buffering=0) as f:
            f.seek(part['offset'])
            assert f.readinto(buf[count:count+part['size']])==part['size']
            count+=part['size']
    assert count==size
    return a
def site_trial(meta,site):
    a=load(meta,site)
    before=sha(a)
    w=(c.c_uint16*(H*W)).from_buffer(a)
    assert not lib.convert(w)
    initial=sha(a)
    pinned={17:'97a41bc4f38e33dcdfaee7315ff22a027e017d9809624f4b73f09f100be054c3',
            23:'51e490207c57a547e6e3c4e10857bf19cfc0ac8a200900f00ce7c5de9e92bdd8'}
    if site in pinned:assert initial==pinned[site]
    for t in TASKS:
        with open(t+'.f32','rb') as fp:
            fp.seek(SITES.index(site)*nbytes)
            factors=fp.read(nbytes)
        assert len(factors)==nbytes
        numbers=(c.c_double*20)()
        status=lib.compare(w,factors,numbers)
        if status:raise RuntimeError(('metrics failed',site,t,status))
        assert sha(a)==initial
        rc=lib.move(w,factors,1)
        if rc:raise RuntimeError(('encode',site,t,rc))
        changed=sha(a)
        assert changed!=initial
        rc=lib.move(w,factors,-1)
        if rc:raise RuntimeError(('decode',site,t,rc))
        assert initial==sha(a)
        assert int(numbers[0])==H*W and all(map(math.isfinite,numbers))
        assert numbers[3]>0
        accuracy={k:math.sqrt(numbers[j]/numbers[3]) for j,k in enumerate(('naive','q16','map'),4)}
        yield dict(site=site,task=t,bf16_sha=before,fp16_sha=initial,installed_sha=changed,restored_sha=sha(a),factor_sha=sha(factors),
                   values=list(numbers),relative_error=accuracy)
if __name__=='__main__':
    assert sys.byteorder=='little'
    manifest=(ROOT/'manifest.json').read_bytes()
    assert sha(manifest)=='ddc09c8c476cdecd9959c531842907f43f02a7c7db65f2e2fe6f3b522bcead17'
    meta=json.loads(manifest)
    rows=[r for site in SITES for r in site_trial(meta,site)]
    print(json.dumps(dict(rows=rows,site_bytes=size,factors_per_site=nbytes,maxrss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                          passed=all(r['relative_error']['map']<=.1 for r in rows)),indent=2))
