"""Check the injection and index stream independently on a finite stress design."""
import os,json,hashlib
import numpy as np
from control import ALPHABET,BF,check,native,nearest,move,forward,Bits,restore,rank,alphabet,checksum


def deltas():
    # Both zeros, positive and negative subnormals, normal exponent boundaries and midpoint ties.
    mags = {0,1,2,3,0x400000,0x7ffffe,0x7fffff,0x3f800000}
    for e in range(1,127):
        for m in (0,1,2,3,0x3fffff,0x400000,0x400001,0x7ffffd,0x7ffffe,0x7fffff):
            mags.add((e<<23)+m)
    return np.array([v|s for v in sorted(mags) for s in (0,1<<31)],'<u4').view('<f4')


def challenge():
    api = native()
    words = ALPHABET
    check(len(BF)==32514 and alphabet(words),'alphabet')
    total = failures = stationary = repaired = 0
    largest = 0.
    rolling = hashlib.sha256()
    steps = deltas()
    for z in steps:
        d = np.full_like(words,z)
        expect = forward(words,d)
        ordinary = np.where(d==0,expect,nearest(expect-d))
        escaped = ordinary.view('<u4')!=BF
        new = np.empty_like(words)
        i = api.complete(words,d,new,len(new))
        check(i==0,'round trip '+str((int(z.view('<u4')),i)))
        check(np.array_equal(new.view('<u4')!=expect.view('<u4'),escaped),'only exceptions')
        # No exception can coincide with any ordinary result. Inspect all output bytes.
        damaged = new[escaped].view('<u4')
        if len(damaged):
            check(len(np.unique(damaged))==len(damaged),'reused reserved word')
            check(not np.isin(damaged,expect.view('<u4'),kind='sort').any(),'ordinary image collision')
            # Recover the index from an independent binary64 description of the offset.
            e = max(-64,int(np.frexp(abs(float(z)))[1])-1)
            h = 2.**(e-22)
            a = round(float(z)/h)
            delta = new[escaped].astype('d')/h-a
            k = np.abs(delta)
            check(((k-514)%4==0).all() and k.min()>=514,'invalid bin')
            src = (e+114)*128-1-(k-514)/4
            check(np.array_equal(src,(BF[escaped]>>16)&32767) and
                  np.array_equal(delta<0,np.signbit(words[escaped])),'wrong exceptional source')
            largest = max(largest,float(np.max(np.abs(new[escaped].astype('d')-expect[escaped]))))
        total += len(new)
        failures += int(np.count_nonzero((expect-d).view('<u4')!=BF)) if z else 0
        stationary += int(np.count_nonzero(new.view('<u4')==BF))
        repaired += int(escaped.sum())
        rolling.update(memoryview(new).cast('B'))

    # Adversarial offsets on every input. Decode nonadjacent states and recover directly.
    rng = np.random.default_rng(42688)
    old = np.zeros_like(words)
    x = words.copy()
    hashes = []
    for _ in range(9):
        d = rng.choice(steps,len(x))
        move(api,x,old,d)
        ref = words.copy()
        move(api,ref,np.zeros_like(old),d)
        check(np.array_equal(ref.view('<u4'),x.view('<u4')),'peel vs direct')
        hashes.append(checksum(x))
        old = d
    move(api,x,old,np.zeros_like(old))
    check(np.array_equal(x.view('<u4'),BF),'root')
    rejected = 0
    for invalid in (np.inf,np.nan,1.5,-2):
        bad = np.ones_like(x)
        bad[-1] = invalid
        code = api.change(x,np.zeros_like(x),bad,x.size)
        check(code==x.size and np.array_equal(x.view('<u4'),BF),'wrote before rejecting displacement')
        rejected += 1
    y = x.copy()
    y[-1] = np.nextafter(np.float32(1),np.float32(0))
    before = checksum(y)
    check(api.change(y,np.zeros_like(y),np.ones_like(y),y.size)==len(y) and before==checksum(y),'rejected source')
    check(not api.accepts(float('nan'),.5) and not api.accepts(1.,float('nan')),'nonfinite accepted')
    side = []
    # Every (including singleton) compatible group for 4 offsets, and a mixed sample.
    for z in (np.float32(0),np.float32(-.5),np.float32(2**-17),np.float32(.99999994),None):
        d = np.full_like(words,z) if z is not None else rng.choice(steps,len(words))
        y = forward(words,d)
        tape = Bits()
        tape.pack(words,y,d)
        result,end = restore(y,d,tape.data,0)
        check(end==tape.used and np.array_equal(result.view('<u4'),BF),'index recovery')
        if z is not None:
            _,counts = np.unique(y.view('<u4'),return_counts=True)
            exact = sum(int(n)*(int(n)-1).bit_length() for n in counts)
            check(exact==end,'bit count')
        side.append(end)
    return dict(words=len(BF),shifts=len(steps),exposures=total,raw_misses=failures,
        repaired=repaired,stationary=stationary,largest=largest,sha=rolling.hexdigest(),
        no_write=rejected+1,states=hashes,side_bits=side,root=checksum(x))


if __name__=='__main__':print(json.dumps(challenge(),sort_keys=True,indent=1))
