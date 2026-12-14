"""Three fixed, self-identifying orders. All mutable input belongs to one owner."""
import ctypes as ct
import threading
from pathlib import Path
import numpy as np
from itertools import permutations
from labels import HOME,api
import group_ops as gs
from site_runtime import Sites

# DFS preorder of all nonempty ordered subsets.
ORDERS=tuple(sorted(''.join(z) for k in (1,2,3) for z in permutations('ABC',k)))
# First encounter all singletons, then every full word followed by removal
# of its first item. The last step is total reversal.
PATH=('A','B','C')+tuple(t for full in ORDERS if len(full)==3 for t in (full,full[1:]))+('',)
assert sorted(PATH[:-1])==list(ORDERS)
HEAVY=((127,-128,127,-128,-128,-127,5),(-128,127,-128,-128,-128,127,5),
       (0,0,0,-128,-128,-127,5))


def test_packet(args,z=False):
    a,b,c,x,y,row,s=args
    rows=bytes([255 if row<0 else 0])*288+bytes([abs(row)])*96
    band=bytes(v&255 for v in (a,b,c,x,y))
    f=(band+bytes(5*23))*8 if z else band*192
    return gs.encode(tuple(gs.Step(i,0,0 if z else 3,s,rows,f) for i in gs.SITES))


def menus():
    root=HOME.parent/'generation/functions-run'
    a,b,c=[(root/(p+'.bin')).read_bytes() for p in ('sibling','cross','real')]
    return dict(learned=(a,b,c),mixed=(a,b,test_packet(HEAVY[2],True)),
                heavy=tuple(map(test_packet,HEAVY)))


def library(packets):
    gs.require(type(packets)==tuple and len(packets)==3 and all(type(p)==bytes for p in packets)
            and len(set(packets))==3,'distinct immutable packets')
    return dict(zip(gs.SITES,zip(*(gs.decode(p) for p in packets))))


class Owner:
    spans=Sites.spans

    def __init__(self,data,packets):
        gs.require(tuple(sorted(data))==gs.SITES,'exactly three sites')
        self.data={i:data[i] for i in gs.SITES}
        self.layout=self.spans()
        self.lock=threading.Lock()
        self.root=self.live=gs.anchors(self.data)
        self.current=''
        self.packets=packets
        self.pins=tuple(map(gs.sha,packets)) if library(packets) else ()
        self.good=True

    def move(self,want):
        with self.lock:
            gs.require(self.good and self.layout==self.spans() and self.live==gs.anchors(self.data),'exclusive owner')
            gs.require(type(want)==str and want in ('',)+ORDERS and want!=self.current,'menu order')
            bank=library(self.packets)
            gs.require(self.pins==tuple(map(gs.sha,self.packets)),'different library')
            keep=0
            old=self.current
            while keep<min(len(want),len(old)) and old[keep]==want[keep]:keep+=1
            steps=[64-ord(x) for x in reversed(old[keep:])]+[ord(x)-64 for x in want[keep:]]
            cmd=(ct.c_int*len(steps))(*steps)
            params={site:gs.Program([(item,1) for item in ops]) for site,ops in bank.items()}
            def run(write):
                out={}
                for k,x in self.data.items():
                    score=(ct.c_int64*7)()
                    ok=api().carry(x.ctypes.data,len(x),params[k].operations,len(steps),
                                   cmd,not old,not want,write,score)
                    gs.require(ok==0,'C ABI')
                    out[str(k)]=list(score)
                return out
            dry=run(0)
            if any(q[0] for q in dry.values()):raise OverflowError(dry)
            self.good=False
            gs.require(run(1)==dry,'changed between sweeps')
            sha=gs.anchors(self.data)
            gs.require(want or self.root==sha,'did not restore')
            self.good=True
            self.current=want
            self.live=sha
            return dict(want=want,ops=steps,sha=sha,site=dry,
                        scratch=sum(p.nbytes for p in params.values())+ct.sizeof(cmd))


def paths(weights,packets,oracle=None):
    owner=Owner(weights,packets)
    log=[]
    known={'':owner.root}
    for name in tuple(x for state in ORDERS for x in (state,''))+PATH:
        item=owner.move(name)
        gs.require(item['sha']==known.setdefault(name,item['sha']),'direct vs transition')
        if oracle is not None and name:
            import hashlib
            for k,w in weights.items():
                q=oracle[str(k)]['orders'][name]
                got=hashlib.sha256(memoryview(w).cast('B')).hexdigest()
                gs.require(q['digest']==got,'matrix disagreement '+str((name,k,got,q['digest'])))
                gs.require(item['site'][str(k)][1:5]==oracle[str(k)]['counts'],'width disagreement')
                if len(log)<30:
                    gs.require(item['site'][str(k)][5]==oracle[str(k)]['steps'],'selection disagreement')
                    gs.require(item['site'][str(k)][6]==q['changed'],'edit count')
        log.append(item)
    gs.require(owner.live==owner.root and len(known)==16 and len(log)==46,'stack coverage')
    return log
