from projection import load,sha,size,nbytes,ROOT,SITES,TASKS
import ctypes as c,resource,sys,json
from pathlib import Path
run=c.CDLL('./side.so').side
run.argtypes=[c.c_void_p,c.c_void_p,c.c_int,c.c_void_p,c.c_int,c.c_void_p]

def sample(meta,site,baseline):
    from projection import lib
    b=load(meta,site)
    addr=(c.c_uint16*(size//2)).from_buffer(b)
    assert lib.convert(addr)==0
    src=sha(b)
    for task in TASKS:
        prev=baseline[site,task]
        assert src==prev['fp16_sha']
        with open(task+'.f32','rb') as f:
            f.seek(nbytes*SITES.index(site))
            p=f.read(nbytes)
        assert sha(p)==prev['factor_sha']
        z=(c.c_int64*5)()
        assert not run(addr,p,0,None,0,z)
        bits,ambiguous,maxrun,misses,raw=z
        assert sha(b)==src and raw==prev['values'][9]
        stream=(c.c_ubyte*((bits+7)//8))()
        assert not run(addr,p,1,stream,bits,None)
        merged=sha(b)
        assert src!=merged and not run(addr,p,2,stream,bits,None)
        assert sha(b)==merged and not run(addr,p,3,stream,bits,None)
        assert src==sha(b)
        yield dict(site=site,task=task,before=src,after=sha(b),ordinary_sha=merged,
                   stream_sha=sha(stream),bits=bits,aux_bytes=len(stream)+8,
                   ambiguous=ambiguous,largest_run=maxrun,snap_errors=misses,raw_errors=raw)
if __name__=='__main__':
    m=(ROOT/'manifest.json').read_bytes()
    assert sha(m)=='ddc09c8c476cdecd9959c531842907f43f02a7c7db65f2e2fe6f3b522bcead17'
    previous={(o['site'],o['task']):o for o in json.loads(Path('observed.json').read_text())['rows']}
    rows=[r for site in SITES for r in sample(json.loads(m),site,previous)]
    print(json.dumps(dict(rows=rows,maxrss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
          below_one_percent=all(r['aux_bytes']<.01*size for r in rows)),indent=2))
