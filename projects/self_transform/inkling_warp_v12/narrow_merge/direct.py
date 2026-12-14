"""Numerical check against the conventional two-byte merge."""
import ctypes as c
import hashlib,json,os,sys,resource,time,platform
from pathlib import Path
import numpy as np
import control as ordinary

from control import check,checksum,HEIGHT,WIDTH,SITES,TAGS
HERE=Path(__file__).parent
SETS=[''.join(k for j,k in enumerate(TAGS) if (mask>>j)&1) for mask in range(1,16)]
FORMATS={'bf16':1,'fp16':2}
DIRECT=HERE/'../float_merge/measured.json'


class Report(c.Structure):
    _fields_=[(z,c.c_uint64) for z in
        'words rows native_fail source_fail conversion idx_bits ambiguous carriers failed_rows biggest_cell peak_bits flips accepted_words side_ok recovered'.split()]+[
        ('min_margin',c.c_int64)]+[(z,c.c_double) for z in
        'target_ss render_ss stored_ss embedded_ss worst_render worst_stored worst_embedded'.split()]

    def summary(self):
        a={z:getattr(self,z) for z,_ in self._fields_}
        a['side_B']=(self.idx_bits+7)//8+(8 if self.idx_bits else 0)
        return a


def library():
    lib=c.CDLL(os.environ['LIB_NARROW'])
    half=np.ctypeslib.ndpointer(dtype='<u2',flags='C_CONTIGUOUS,ALIGNED')
    f=np.ctypeslib.ndpointer(dtype='<f4',flags='C_CONTIGUOUS,ALIGNED')
    for fn in (lib.report_bytes,lib.record_bytes):
        fn.restype=c.c_size_t
        fn.argtypes=[]
    check(c.sizeof(Report)==lib.report_bytes(),'record layout')
    lib.ranges.argtypes=[half,f,c.c_int,c.c_size_t,half]
    lib.assess.argtypes=[half,f,c.c_int,c.c_uint,half,half,c.POINTER(Report)]
    lib.row_io.argtypes=[half,f,c.c_int,c.c_uint,c.c_int]
    return lib


def read_bf(stream,ref,site):
    raw=stream.read(HEIGHT*WIDTH*2)
    check(len(raw)==HEIGHT*WIDTH*2,'length')
    words=np.frombuffer(raw,'<u2').reshape(HEIGHT,WIDTH)
    expanded=hashlib.sha256()
    for off in range(0,HEIGHT,96):
        expanded.update((words[off:off+96].astype('<u4')<<16).tobytes())
    check(expanded.hexdigest()==ref['matrices'][str(site)]['word_sha'],'BF16 source')
    return words


def trial(api,site,x,refs,models):
    ranks={name:{k:Report() for k in FORMATS} for name in SETS}
    h={name:{k:hashlib.sha256() for k in ('active','sum')} for name in SETS}
    shorter={name:{kind:{k:hashlib.sha256() for k in ('ordinary','encoded')} for kind in FORMATS} for name in SETS}
    for lo in range(0,HEIGHT,96):
        tile=x[lo:lo+96]
        parts={k:ordinary.product(p[site],lo,lo+len(tile)) for k,p in models.items()}
        z=np.empty_like(tile)
        y=np.empty_like(tile)
        values=(tile.astype('<u4')<<16).view('<f4')
        for t in SETS:
            d=np.zeros(tile.shape,dtype='<f4')
            for k in t:d+=parts[k]
            f32=ordinary.forward(values,d)
            h[t]['active'].update(memoryview(f32).cast('B'))
            h[t]['sum'].update(memoryview(d).cast('B'))
            for k,fmt in FORMATS.items():
                stat=ranks[t][k]
                code=api.assess(tile,d,fmt,len(tile),y,z,c.byref(stat))
                check(code==0,'measure '+str(code))
                conventional=(ordinary.nearest(f32).view('<u4')>>16).astype('<u2') if fmt==1 else f32.astype('<f2').view('<u2')
                check(np.array_equal(y,conventional),'render')
                shorter[t][k]['ordinary'].update(memoryview(y).cast('B'))
                shorter[t][k]['encoded'].update(memoryview(z).cast('B'))
    out={}
    for t in SETS:
        need=refs[t][str(site)]
        check(h[t]['active'].hexdigest()==need['hashes']['ordinary'],'conventional FP32')
        out[t]={'sum':h[t]['sum'].hexdigest()}
        for k,rec in ranks[t].items():
            check(rec.words==rec.side_ok==HEIGHT*WIDTH and rec.rows==HEIGHT and rec.recovered==rec.accepted_words,'counts')
            check(abs(rec.target_ss/need['delta_ss']-1)<1e-10,'energy')
            out[t][k]=dict(**rec.summary(),ordinary=shorter[t][k]['ordinary'].hexdigest(),
                encoded=None if rec.failed_rows else shorter[t][k]['encoded'].hexdigest())
    return out


def run():
    api=library()
    tick=time.perf_counter
    start=tick()
    ref=json.loads((HERE/'../response/domain.json').read_bytes())
    refs=json.loads(DIRECT.read_bytes())['states']
    models=ordinary.catalogue()
    output={}
    roots={}
    read_s=0.
    for i in SITES:
        t=tick()
        x=read_bf(sys.stdin.buffer,ref,i)
        read_s+=tick()-t
        roots[i]=checksum(x)
        output[i]=trial(api,i,x,refs,models)
        del x
        print('verified',i,round(tick()-t,3),file=sys.stderr,flush=True)
    check(not sys.stdin.buffer.read(1),'trailer')
    elapsed=tick()-start
    return dict(sites=output,roots=roots,elapsed_s=elapsed,read_s=read_s,
        record_bytes=api.record_bytes(),rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        platform=platform.system(),arch=platform.machine(),numpy=np.__version__)


if __name__=='__main__':
    check(sys.argv[1:]==['--direct'],'require --direct')
    print(json.dumps(run(),sort_keys=True,indent=1,allow_nan=False))
