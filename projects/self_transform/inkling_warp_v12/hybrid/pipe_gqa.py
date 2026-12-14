"""The host never uses a restored projection or a clean copy to answer a device request."""
import os,sys,json,struct,hashlib,time,subprocess,base64
from pathlib import Path
from generate12 import key,cpu_tree
import numpy as np
import group_ops as g
from program12 import require,anchors

clock=time.perf_counter


def wire(x):return memoryview(x).cast('B')


def tree(w,k):
    raw=wire(w)
    # Same framing as the earlier host but retain digests only, never matrix bytes.
    t=struct.pack('<4sIII',b'CL12',k,*w.shape)
    parts=[hashlib.sha256(raw[i:i+2560]).digest() for i in range(0,len(raw)-2559,2560)]
    tail=bytes(raw[len(parts)*2560:])+t
    parts.extend(hashlib.sha256(tail[i:i+2560]).digest() for i in range(0,len(tail),2560))
    while len(parts)>1:
        if len(parts)%2:parts.append(parts[-1])
        parts=[hashlib.sha256(a+b).digest() for a,b in zip(parts[::2],parts[1::2])]
    return parts[0].hex()


def register(w,packets,names):
    start=clock()
    rt=g.Runtime(w,os.environ['LIFT'])
    out={};roots={};flats={}
    for name in dict.fromkeys(['',*names]):
        todo=[packets[c] for c in name]
        if name:rt.move(todo)
        roots[key(todo)]=[tree(w[k],k) for k in g.SITES]
        flats[name]=rt.sha
        out[name]=key(todo)
        if name:rt.move([])
        require(rt.sha==rt.root,'registration restore')
    require(len(roots)==len(out) and len(set(flats.values()))==len(flats),'collision')
    return dict(names=out,roots=roots,flat=flats,seconds=clock()-start)


class Client:
    def __init__(self):
        self.sent=self.got=0
        self.active=''
        self.calls=[]
        self.start=clock()
        self.io=subprocess.Popen(['node','worker.mjs'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,bufsize=0)
        try:
            self.first,_=self._receive('ready')
            self.first['ready_s']=clock()-self.start
        except BaseException:
            self.close(False)
            raise

    def _read(self,n):
        require(0<=n<=16<<20,'response')
        b=bytearray(n)
        pos=0
        while pos<n:
            c=self.io.stdout.readinto(memoryview(b)[pos:])
            require(c>0,'Doppler pipe closed')
            pos+=c
        self.got+=n
        return b

    def _write(self,b):
        z=wire(b)
        while z:
            i=self.io.stdin.write(z)
            require(i>0,'pipe')
            self.sent+=i
            z=z[i:]

    def _receive(self,name):
        n,=struct.unpack('<I',self._read(4))
        require(n<1048576,'response format')
        x=json.loads(self._read(n))
        require(x['kind']==name,'response ordering')
        size=x.pop('size')
        return x,self._read(size)

    def send(self,name,parts=(),**kw):
        start=clock()
        q=json.dumps(dict(kind=name,**kw),separators=(',',':'),allow_nan=False).encode()
        self._write(struct.pack('<I',len(q))+q)
        for x in parts:self._write(x)
        out,data=self._receive(name)
        out['seconds']=clock()-start
        return out,data

    def provision(self,w,packets,check):
        rec=[]
        for k in g.SITES:
            q=w[k]
            require(q.flags.c_contiguous and q.shape==(2304,3072) and q.dtype==np.float32,'deployment')
            note,_=self.send('weights',(q,),site=k)
            require(note['sha']==hashlib.sha256(wire(q)).hexdigest() and note['bytes']==q.nbytes,'upload')
            rec.append(note)
        self.labels=check['names']
        self.roots=check['roots']
        self.base=check['flat']['']
        self.bound,_=self.send('bind',root=self.base,roots=self.roots,packets={
            k:base64.b64encode(raw).decode() for k,raw in packets.items()})
        require(self.bound['opening']==self.base and self.bound['returnBytes']==100,'bound')
        self.receipts=rec

    def attach(self,tag,data):
        vectors=[p for site in g.SITES for p in data[site]]
        n=vectors[0].shape[0]
        h=hashlib.sha256()
        for a in vectors:
            require(a.dtype==np.float32 and a.flags.c_contiguous,'adapter layout')
            h.update(wire(a))
        require([x.shape for x in vectors]==[(n,3072),(2304,n)]*3,'dimensions')
        result,_=self.send('factors',vectors,tag=tag,rank=n)
        require(result['sha']==h.hexdigest(),'factor transfer')
        result['bytes']=sum(x.nbytes for x in vectors)
        return result

    def move(self,name,fault=0):
        prev=self.active
        result,_=self.send('move',stack=list(name))
        require(result['code']==fault,'unexpected numerical fault')
        self.active=name if not fault else prev
        require(result['current']==self.labels[self.active] and result['trees']==self.roots[result['current']],'state')
        result.update(before=prev,attempt=name,after=self.active)
        return result

    def read(self,k,x,adapters=()):
        require(x.dtype==np.float32 and x.flags.c_contiguous and x.shape[1]==3072 and 0<len(x)<=900,'input')
        note,data=self.send('matmul',(x,),site=k,rows=len(x),adapters=list(adapters))
        require(note['current']==self.labels[self.active],'state in flight')
        y=np.frombuffer(data,dtype='<f4').reshape(len(x),2304)
        require(np.isfinite(y).all(),'nonfinite')
        self.calls.append((k,len(x),note['device_ms'],note['seconds']))
        return y

    def finish(self):
        require(not self.active,'finish at base')
        end,_=self.send('finish')
        require(end['closing']==self.base and not end['unhandled'],'byte check')
        self.close(True)
        return dict(ready=self.first,provision=self.receipts,bound=self.bound,end=end,
                    to_worker=self.sent,from_worker=self.got,projections=len(self.calls),
                    rows=sum(r[1] for r in self.calls),product_s=sum(r[3] for r in self.calls),
                    elapsed_s=clock()-self.start)

    def close(self,normal=False):
        self.io.stdin.close()
        if not normal and self.io.poll() is None:self.io.terminate()
        self.io.stdout.close()
        rc=self.io.wait(timeout=20)
        if normal:require(rc==0,'worker exit')

    def __enter__(self):return self

    def __exit__(self,*exc):
        if self.io.poll() is None:self.close()
