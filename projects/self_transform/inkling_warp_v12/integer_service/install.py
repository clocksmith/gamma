"""Enroll the HMPT menu independently of language evaluation. Empty string is raw BF16."""
from time import perf_counter_ns as tick
from pathlib import Path
from holder import Grid,native,load,ALL,RAW,need,owner,digest
from registry import LETTERS,index,name,path


def state(n):return '' if n==RAW else name(n) if n else '~'


def for_owner(ref):
    # The shared grid engine addresses bit masks by numerical position. Only
    # the independent checked destination table has symbolic keys.
    out={}
    for site,s in ref['sites'].items():
        need(set(s['targets'])=={name(i) for i in range(16)},'menu')
        out[site]=dict(s,targets={ALL[i]:s['targets'][name(i)] for i in range(16)})
    return out


class Resident:
    def __init__(self,o):
        self.o=o
        self.ready=False
        self.expected={}
        self.original=owner.flat(o.w)
        self.state=''

    def register(self,sites):
        o=self.o
        need(not self.ready and o.pos==RAW and not self.expected,'preflight')
        start=tick()
        self.expected['']=o.ref()
        for mask in range(16):
            stamp=o.change(mask)
            need(stamp==o.check(sites),'registered encoding')
            self.expected[state(mask)]=stamp
        need(o.change(RAW)==o.check(sites)==self.expected[''],'registration exit')
        self.ready=True
        self.by_mask={i:self.expected[state(i)] for i in range(RAW,16)}
        # Both dictionaries reference the same digest bytes.
        return dict(o.detail(),registry=17*128,rehearsal_ns=tick()-start,
                    roots={k:v.hex() for k,v in self.expected.items()})

    def switch(self,dest):
        t=tick()
        src=self.state
        need(self.ready and src is not None and src!=dest and dest in self.expected and
             not self.o.f.flags.writeable,'transition')
        self.state=None
        target=RAW if dest=='' else 0 if dest=='~' else index(dest)
        v=self.o.change(target,self.by_mask)
        self.state=dest
        return dict(ns=tick()-t,source=src,destination=dest,hash=v.hex())

    def close(self):
        need(self.state=='' and self.o.pos==RAW and self.o.ref()==self.expected[''] and
             owner.flat(self.o.w)==self.original and (self.o.side is None or not self.o.side.any()),'BF16 exit')
        self.ready=False


def load_both(w,f,ref):
    need(ref['eligible'] and digest(f).hex()==ref['decoded'],'frozen arithmetic')
    sites=for_owner(ref)
    source=[sites[k]['source'] for k in owner.SITES]
    need(owner.flat(w)==source,'base')
    api=native()
    start=tick()
    arms={'embedded':Resident(Grid(api,w,f,2,sites)),'index':Resident(Grid(api,w,f,1,sites))}
    need(owner.flat(w)==source,'proof wrote a weight')
    ledger={k:v.register(sites) for k,v in arms.items()}
    need((arms['index'].o.e==arms['embedded'].o.e).all(),'scale exponents')
    need(owner.flat(w)==source,'rehearsal restoration')
    return arms,dict(ledger,stored=w.nbytes,adapter_bytes=f.nbytes,preparation_ns=tick()-start,
        threads=api.team(),vector_bits=api.width_fast(),roster=LETTERS)


def exercise(x,idle):
    need(x.state=='' and idle in ('raw','integer'),'entry')
    def measure(tag):
        t=tick()
        entry=x.switch(tag)
        entry['wall_ns']=tick()-t
        return entry
    first=measure('~') if idle=='integer' else None
    rec=[measure(tag if tag or idle=='raw' else '~') for tag in path()]
    last=measure('') if idle=='integer' else None
    need(x.state=='' and owner.flat(x.o.w)==x.original,'exit')
    return dict(idle=idle,enter=first,changes=rec,leave=last)


def verify_fixture():
    import check_registry,packets
    from holder import read
    files=check_registry.files()
    files['H']=(Path(__file__).resolve().parent/'../generation/functions-run/q2.bin',packets.Q2)
    f,_,_=packets.unpack(files,legacy=True)
    w=read()
    before=owner.flat(w)
    arms,ledger=load_both(w,f,load('fixture.json'))
    need(before==owner.flat(w),'initial')
    for arm,x in arms.items():
        for target in ('~','H','HM','HMP','MP','HMPT','T','~','','M',''):
            x.switch(target)
        x.close()
        need(before==owner.flat(w),'source after test')
    return dict(source=before,roots={k:ledger[k]['roots'] for k in arms},
                recovery={k:ledger[k]['external'] for k in arms})


if __name__=='__main__':
    import json,sys
    need(sys.argv[1:]==['--fixture'],'mode')
    print(json.dumps(verify_fixture(),sort_keys=True,indent=1))
