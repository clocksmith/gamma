"""Exercise the reversible scalar domain, attachment and bad-request rejection on a small input."""
import time
from hashlib import sha256
import numpy as np
from rows import (D, MODEL, EXACT, NATIVE, EXTERNAL, floats, words, shift, digest, build,
                  authorize, pack, unpack)
from compile_row import teach, distill, head


def reject(fn):
    try:fn()
    except ValueError:return
    raise AssertionError('Invalid request accepted')


def test():
    finite=np.arange(65536,dtype='<u2')
    finite=finite[(finite&0x7f80)!=0x7f80]
    assert len(finite)==65280 and np.array_equal(words(floats(finite)),finite)
    ok=bad=0
    for st in (-50,-22,-15,-12,-8,-3,2):
        for q in (-127,-7,-1,0,1,7,127):
            delta=np.asarray(q*2.**st,dtype='<f4')
            y=shift(finite,delta,1)
            z=shift(y,delta,-1)
            safe=(z==finite)
            if not q:assert safe.all()
            assert len(np.unique(y[safe]))==int(safe.sum())
            ok+=int(safe.sum());bad+=int((~safe).sum())
    assert bad>0
    for b in (4,8):
        mx=2**(b-1)-1
        a=(np.arange(D)%(2*mx+1)-mx).astype('i2')
        assert np.array_equal(a,unpack(pack(a,b),b))
        reject(lambda:unpack(bytes([128])*(D*b//8),b))
    print('scalar cases',ok+bad,'admitted',ok,'rejected',bad)
    rng=np.random.default_rng(181)
    X=head(rng.normal(size=(16,D)),np.ones(D)*5)
    yes,no=words(rng.normal(size=(2,D))*.02)
    task,profile=sha256(b'a').hexdigest(),sha256(b'abc').hexdigest()
    correction=teach(X,'1001100110010101',yes,no)
    precise=(yes^correction.row).astype('<u2').tobytes()
    identity=(yes^yes).astype('<u2').tobytes()
    def trial(mode,bits,first,second):
        raw=build(yes,task,profile,mode,bits,[first,second])
        pin=digest(raw)
        a=authorize(raw,task,profile,pin,yes)
        u=yes.copy()
        reject(lambda:authorize(raw,MODEL,profile,pin,u))
        reject(lambda:authorize(raw,task,profile,b'0'*32,u))
        reject(lambda:authorize(raw[:-1],task,profile,pin,u))
        changed=raw[:-48]+bytes([raw[-48]^64])+raw[-47:-32]
        forged=changed+digest(changed)
        reject(lambda:authorize(forged,task,profile,pin,u))
        assert np.array_equal(u,yes)
        for j in [0,1,0]:
            v=a.apply(u,j)
            if mode==EXTERNAL:
                assert v is not None and np.isfinite(v).all()
            else:
                assert digest(u)==a.finish[j]
                if not np.array_equal(u,yes):
                    reject(lambda:a.apply(u,j))
                    assert digest(u)==a.finish[j]
                a.apply(u,j,True)
            assert np.array_equal(u,yes)
        return len(raw)
    print('native dense bytes',trial(EXACT,16,precise,identity))
    for b in (4,8):
        for kind in (NATIVE,EXTERNAL):
            begin=time.perf_counter()
            first,second,stats=distill(X,yes,correction.row,b,kind)
            n=trial(kind,b,first,second)
            print(kind,b,n,stats['steps'],round(time.perf_counter()-begin,4))
    reject(lambda:words(np.array([np.nan])))
    reject(lambda:words(np.array([np.inf])))


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertion checks')
    test()
