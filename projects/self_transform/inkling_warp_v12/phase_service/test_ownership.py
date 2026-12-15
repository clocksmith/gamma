"""Numerical ownership and state changes only. No text or predictions."""
from types import SimpleNamespace
import json
import attach_phase as p
from writer import holder


def check():
    r=SimpleNamespace(active=False,busy=False,owners={},words=holder.read())
    modes={}
    for name in ('embedded','controls','side'):
        reg=p.Attached(r,name)
        rec=[]
        for k in (0,1,3,7,6,4,5,2,0,6,0,-1):
            move=reg.move(k)
            reg.o.check()
            rec.append([k,move['digest']])
        modes[name]=dict(roots=rec,bytes=reg.close()['storage'])
        assert not r.owners
        del reg
    return modes


if __name__=='__main__':print(json.dumps(check(),indent=1,sort_keys=True))
