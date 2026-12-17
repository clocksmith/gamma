"""Synthetic exercises and a no-cross-role test. No model or grading inputs."""
from learn import *
from model import unseal,GRAMMAR,SIZES
from tempfile import TemporaryDirectory


def fails(f):
    try:f()
    except (AssertionError,KeyError,ValueError,FileNotFoundError):return
    raise ValueError('bad state accepted')


def run_tests():
    rng=np.random.default_rng(754)
    seed=rng.normal(0,1,(17,2,N,M)).astype('f')
    h=rng.normal(0,.02,(7,M)).astype('f')
    h[0]=1.
    rows=[dict(id=str(k),job='job',i=k,after=GRAMMAR[2+k%4],prediction='01')for k in range(16)]
    altered=lambda s:str(1-int(s))
    tests=0
    for mode in ['plain','alone']:
        x=seed[:,:2 if mode=='alone'else 1]
        for k in kinds(mode):
            for role in roles(mode,k):
                addr=identity(mode,'job',role,k,receipt(mode,rows,x[:16],role))
                p=fit(addr,x[:16],rows,h)
                pin=digest(p)
                assert len(p)<=1024*SIZES[k]
                q,stamp=advise(addr,p,pin,x[16:],h)
                assert len(q)==len(role) and len(stamp)==64
                assert p==fit(addr,x[:16],rows,h)
                fails(lambda:unseal(p,dict(addr,job='other'),pin))
                fails(lambda:unseal(p,addr,'f'*64))
                bad=p[:-1]+bytes([p[-1]^1])
                fails(lambda:unseal(bad,addr,digest(bad)))
                if role!='AB':
                    # Invert every private answer of the partner.
                    change=[dict(r,after=''.join((b if c==role else altered(b))for b,c in zip(r['after'],'AB')))for r in rows]
                    v=x[:16].copy()
                    if mode=='alone':
                        v[:,int(role=='A')]*=-1
                    assert receipt(mode,change,v,role)==addr['root']
                    assert fit(addr,v,change,h)==p
                tests+=1
    # A cold decision cannot use a future label, and a missing file cannot be silently replaced.
    with TemporaryDirectory()as temp:
        s=Path(temp)
        t=s/'old'
        t.mkdir()
        a=train('plain','change8',rows,seed[:16,:1],h,t)
        g=rows[-1]
        b=train('plain','change8',rows[:-1]+[dict(g,after='00')],seed[:16,:1],h,s)
        assert a['answers']==b['answers'] and a['updates']!=b['updates']
        f=a['files']
        d=t/'change8'
        (d/'job-A.skill').unlink()
        fails(lambda:vote(f,d,'plain','change8','job',seed[-1:,:1],h))
        alone=vote({'job':{'B':f['job']['B']}},d,'plain','change8','job',seed[-1:,:1],h,'B')
        assert alone[0]in ['0','1']
    print(tests,'programs passed')


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions')
    run_tests()
