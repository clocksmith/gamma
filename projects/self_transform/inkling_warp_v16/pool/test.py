import base64
import numpy as np
from predict import Reader,unit
from check import independent


def check():
    gen=np.random.default_rng(42105)
    a=Reader()
    rows=[]
    for i in range(340):
        tag='j%02d'%(i%20+1)
        raw=gen.integers(-127,128,448,dtype=np.int8).tobytes()
        x=unit(base64.b64encode(raw))
        g=float(gen.normal())
        info=dict(gap=g,bytes=base64.b64encode(raw).decode())
        if i<320:
            y=int(g>0)^int(i%3==0)
            v=a.ask(tag,x,g) if i<6 else None
            if i==0:
                assert np.all(v==np.tanh(g/3))
            a.append(tag,x,g,y)
            rows.append(dict(fields=[info],job=tag,label=str(y)))
        else:
            rows.append(dict(fields=[info],job=tag,label=None))
    def trial(b,j):
        matrix=independent(rows,0,j)
        for i,r in enumerate(rows[320:]):
            t=r['fields'][0]
            values=b.ask(r['job'],unit(t['bytes']),t['gap'])
            assert np.allclose(values,matrix[i],atol=1e-10,rtol=0)
    trial(a,None)
    trial(a.without('j08'),'j08')
    print('80 synthetic scores before removal, 80 after')


if __name__=='__main__':
    assert __debug__
    check()
