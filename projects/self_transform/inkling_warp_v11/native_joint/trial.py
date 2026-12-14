"""An exclusive writer and a clean process communicating through one RAM-only projection."""
import argparse,ctypes as c,hashlib,json,sys,os,time,subprocess,resource,gc
from multiprocessing.shared_memory import SharedMemory
from pathlib import Path
import numpy as np
import joint as j
import storage as st

MAX=2*3072*2304
def rss():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*(1 if sys.platform=='darwin' else 1024)
class Decoder:
    def __init__(self,pin):
        self.pin=pin
    def __enter__(self):
        self.segment=SharedMemory(create=True,size=MAX,track=False)
        try:
            self.reader=subprocess.Popen([sys.executable,'-B','only_active.py',self.segment.name,self.pin],
                    stdin=subprocess.PIPE,stdout=subprocess.PIPE,close_fds=True)
            j.require(self.reader.stdout.readline()==b'ready\n','decoder process')
        except BaseException:
            self.segment.close()
            raise
        finally:self.segment.unlink()
        return self
    def __exit__(self,exc,value,trace):
        self.reader.stdin.close()
        self.reader.stdout.close()
        try:j.require(self.reader.wait(timeout=15)==0,'decoder exit')
        finally:self.segment.close()
    def view(self,i):
        return np.ndarray(j.shape(i),dtype='<u2',buffer=self.segment.buf)
    def export(self,site):
        t=time.perf_counter()
        self.reader.stdin.write(str(site).encode('ascii')+b'\n')
        self.reader.stdin.flush()
        line=self.reader.stdout.readline()
        j.require(line,'reader failed')
        data=json.loads(line)
        size=data['size']
        j.require(size==j.factor_size(j.shape(site)),'export length')
        raw=self.reader.stdout.read(size)
        j.require(len(raw)==size and j.digest(raw).hex()==data['export'],'export digest')
        data.update(sharing_s=time.perf_counter()-t)
        return raw,data

def cast_table():
    import torch
    x=np.arange(65536,dtype='u2')
    finite=(x&32767)<31744
    table=torch.from_numpy(x.view('f2')).bfloat16().view(torch.uint16).numpy().copy()
    actual=np.empty_like(table)
    j.require(j.api.cast_grid(actual.ctypes.data)==0 and np.array_equal(table[finite],actual[finite]),'BF16 cast')
    return table

def feed(site,w,pipe,pin):
    # Directly stream BF16 into the shared projection. Convert the same array by strips.
    hi=hashlib.sha256()
    qs=hashlib.sha256()
    sc=hashlib.sha256()
    for sl in j.core.tiles(len(w)):
        tile=w[sl]
        j.require(pipe.readinto(memoryview(tile).cast('B'))==tile.nbytes,'incomplete weights')
        hi.update(tile)
        x=(tile.astype('u4')<<16).view('f4')
        s=np.amax(abs(x),axis=1,keepdims=True)
        s=np.where(s==0,1.,s)/16384.
        sc.update(s)
        qs.update(np.floor(x/s+.5).astype('<i2'))
        tile[:]=x.astype('<f2').view('u2')
    j.require(dict(shape=list(w.shape),code_sha=qs.hexdigest(),scale_sha=sc.hexdigest())==pin,'projection pin')
    return hi.hexdigest()

def load_raw(arrays):
    ab=arrays.pop(0)
    raw=j.factor_data(ab)
    for item in ab:item.fill(0)
    return raw

def one(site,w,arrays,config,tab,importer):
    raw=load_raw(arrays)
    ref=st.audit(w,raw,site,tab)
    methods={}
    for q in range(4):
        arm=j.ARMS[(q+site)%4]
        tic=time.perf_counter()
        try:info=st.install(w,raw,site,arm,config,ref,tab)
        except ValueError as err:
            j.require(j.digest(w).hex()==ref['initial'] and j.digest(raw).hex()==ref['adapter'],'failure after write')
            if str(err) not in ('strip capacity','capacity or exponent'):raise
            methods[arm]=dict(rejected=str(err),elapsed_s=time.perf_counter()-tic)
            continue
        del raw
        gc.collect()
        # Only the active array, not the rank digits or expected hashes, is given to this reader.
        export,undo=importer.export(site)
        j.require(undo['arm']==arm and undo['active']==info['active'] and
                 j.digest(w).hex()==undo['restored']==ref['initial'] and
                 undo['export']==ref['adapter']==j.digest(export).hex(),'inverse mismatch')
        raw=export
        del export
        peak=rss()+undo['rss']
        j.require(peak<4*1024**3,'combined RSS')
        methods[arm]=dict(install=info,undo=undo,combined_rss=peak,elapsed_s=time.perf_counter()-tic)
    j.require(j.digest(raw).hex()==ref['adapter'] and j.digest(w).hex()==ref['initial'],'final')
    return ref,methods

def record(p,obj):
    with p.open('x') as file:
        json.dump(obj,file,sort_keys=True,indent=2,allow_nan=False)
        file.write('\n')

def main(args):
    import torch
    from experiment import acquire
    from project import label
    torch.set_num_threads(1)
    torch.set_grad_enabled(False)
    args.out.mkdir()
    tic=time.perf_counter()
    j.require(sys.byteorder=='little' and sys.version_info>=(3,13),'environment')
    config=st.configuration('learned/generators.bin',args.pin)
    tab=cast_table()
    t1=time.perf_counter()
    arrays,shapes,src=acquire()
    t2=time.perf_counter()
    print('validated',src['repo'],src['file'],t2-t1,flush=True)
    lookup=json.loads(Path('../peft_live/receipts/start.json').read_bytes())['projection']
    t3=time.perf_counter()
    feed_s=0
    with Decoder(args.pin) as importer:
        t4=time.perf_counter()
        for site,key in enumerate(j.TAGS):
            j.require(time.perf_counter()-tic<10740,'time')
            w=importer.view(site)
            name=label(key)
            j.require(shapes[key]==w.shape,'shape')
            t=time.perf_counter()
            bf=feed(site,w,sys.stdin.buffer,lookup[name])
            delay=time.perf_counter()-t
            feed_s+=delay
            ref,methods=one(site,w,arrays,config,tab,importer)
            item=dict(site=site,key=name,bf16=bf,shape=list(w.shape),feed_s=delay,reference=ref,
                      methods=methods,elapsed_s=time.perf_counter()-t)
            record(args.out/f'{site:03d}.json',item)
            print(site,round(item['elapsed_s'],2),'rejected',
                  [k for k,v in methods.items() if 'rejected' in v],rss(),flush=True)
            w.fill(0)
            del w
    j.require(not sys.stdin.buffer.read(1) and not arrays,'sites')
    elapsed=time.perf_counter()-tic
    record(args.out/'identity.json',dict(source=src,elapsed_s=elapsed,feed_s=feed_s,
        factors_s=t2-t1,launch_s=t4-t3,peak_writer=rss(),config=args.pin,
        platform=sys.platform,torch=str(torch.__version__),numpy=np.__version__,
        words=MAX//2))
    j.require(elapsed<=10800,'measurement time')

if __name__=='__main__':
    a=argparse.ArgumentParser()
    a.add_argument('--public-factors',action='store_true',required=True)
    a.add_argument('--pin',required=True)
    a.add_argument('--out',type=Path,required=True)
    main(a.parse_args())
