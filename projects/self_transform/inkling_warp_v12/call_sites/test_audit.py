"""Offline failure tests with known spectra and clipped heads, independent of the model runtime."""
import math
from audit_sites import VISITS,clip,expected,fraction


def rejects(op):
    try:op()
    except ValueError:return
    raise AssertionError("bad input accepted")


def run():
    pop=expected()
    a=fraction([4,2,1,1],math.sqrt(22))
    assert a["d90"]==2 and a["d99"]==4 and a["captured"]["2"]==20/22
    assert fraction([0,0],0)["d90"] is None
    rejects(lambda:fraction([3,4],5))
    rejects(lambda:fraction([4,3],4))
    rejects(lambda:fraction([math.nan,1],1))
    rows=[]
    for j,i in enumerate(VISITS):
        for key,h in (("q",24),("k",8)):
            r=dict(step=j,layer=i,kind=key,heads=h)
            for k,n in pop.items():
                r[k]=dict(positions=n,hits=[n]+[0]*(h-1),mean=[23.]+[1.]*(h-1),
                          maximum=[24.]+[1.2]*(h-1))
            rows.append(r)
    z=clip(pop,rows)
    assert z[17,"q"]["prompt"]["rate"]==1/24 and z[41,"k"]["nodes"]["rate"]==1/8
    rejects(lambda:clip(pop,rows[:-1]))
    rejects(lambda:clip(pop,[*rows[:-1],rows[0]]))
    rows[1]["prompt"]["hits"][2]=1
    rejects(lambda:clip(pop,rows))
    rows[1]["prompt"]["hits"][2]=0
    rows[2]["predictions"]["mean"][0]=1.
    rejects(lambda:clip(pop,rows))
    print("Independent count, cap and spectrum checks passed. Seven invalid inputs rejected.")

if __name__=="__main__":run()
