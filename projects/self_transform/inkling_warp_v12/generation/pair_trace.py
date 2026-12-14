"""Show the measured Layer 17, row 0 instruction on a demonstration or a local checkpoint."""
from __future__ import annotations
import struct,sys,hashlib,json
from pathlib import Path

HERE=Path(__file__).resolve().parent
DIGEST='f5f74ca06f5941639f8f96f7c62f29c8e270d587a565e642417368cd59f382fc'


def insist(ok,why):
    if not ok:raise ValueError(why)


def packet():
    blob=(HERE/'functions-run/sibling.bin').read_bytes()
    insist(len(blob)==4092 and hashlib.sha256(blob).hexdigest()==DIGEST,'expected the actual learned packet')
    insist(hashlib.sha256(blob[:-32]).digest()==blob[-32:],'file seal')
    insist(struct.unpack('<4sBBH8s',blob[:16])==(b'GS12',1,3,4092,bytes.fromhex('ddc09c8c476cdecd')),'revision')
    step=blob[16+1348:16+2*1348]
    site,axis,mode,scale=step[:4]
    insist((site,axis,mode)==(17,0,3),'sibling map')
    row=(-1 if step[4]&1 else 1)*step[4+288]*(1<<scale)
    t,p,q,s,h=struct.unpack_from('5b',step,4+384)
    a=t*16
    d=16384**2+a*a
    b=(-1 if a<0 else 1)*((2*abs(a)*16384**2+d//2)//d)
    return a,b,p,q,s*row,h*row


def table():
    data=(HERE.parent/'lifts/cycle.inc').read_bytes()
    insist(hashlib.sha256(data).hexdigest()=='0b615484942421b296c6a1f7fdf80afd3cab2ae292a06a97a8c6244aab607ab6','cycle')
    return [int(x) for x in data.decode().split(',') if x.strip()]


def nearest(n):
    return (-1 if n<0 else 1)*((abs(n)+8192)//16384)


def trace(x,y):
    a,b,p,q,dx,dy=packet()
    cycle=table()
    def wave(x,k):return nearest(cycle[((x+512)>>10)%1024]*256*k)
    path=[(x,y)]
    x-=nearest(a*y)
    path.append((x,y))
    y+=nearest(b*x)
    path.append((x,y))
    x-=nearest(a*y)
    path.append((x,y))
    x+=wave(y,p)
    path.append((x,y))
    y+=wave(x,q)
    path.append((x,y))
    x+=dx
    y+=dy
    insist(max(abs(x),abs(y))<2**24,'out of range')
    path.append((x,y))
    x-=dx
    y-=dy
    undo=[(x,y)]
    y-=wave(x,q)
    undo.append((x,y))
    x-=wave(y,p)
    undo.append((x,y))
    x+=nearest(a*y)
    undo.append((x,y))
    y-=nearest(b*x)
    undo.append((x,y))
    x+=nearest(a*y)
    undo.append((x,y))
    insist(path[-2::-1]==undo,'inverse')
    return path,undo


if __name__=='__main__':
    live=sys.argv[1:]==['--live']
    insist(live or len(sys.argv)==1,'run directly or with --live')
    if live:
        from handoff import receive
        from group_ops import Runtime
        import os
        matrices=receive(sys.stdin.buffer,json.loads((HERE.parent/'response/domain.json').read_text()))
        runtime=Runtime(matrices,os.environ['LIFT'])
        def values():
            v=matrices[17][0,[0,128]]
            z=tuple(int(float(x)*2**23) for x in v)
            insist(struct.pack('<ff',*(x/2**23 for x in z))==v.tobytes(),'excluded')
            return z
        path,undo=trace(*values())
        runtime.move([(HERE/'functions-run/sibling.bin').read_bytes()])
        insist(values()==path[-1],'forward in C')
        insist(runtime.move([])['states']==runtime.root and values()==undo[-1],'return in C')
    else:
        path,undo=trace(131072,-65536)
    print(json.dumps(dict(sample='model' if live else 'illustration',program=packet(),apply=path,undo=undo),indent=2))
