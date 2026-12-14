"""Deliberately modify the identity, timings, state path and a tree digest."""
from copy import deepcopy
import audit_grid as a
from check_targets import load,validate

ref=load('fixture.json')
v=load('installed.json')
path=load('../two_byte/requests.json')['switches']


def ledger():
    summary=dict(stored=2*a.WORDS,adapter_bytes=1032192,threads=6,vector_bits=512,
                 roster='HMPT',preparation_ns=50000)
    for k,n in v['recovery'].items():
        summary[k]=dict(payload=42467328,factors=1032192,exponents=6912,external=n,offset=868 if n else 0,
                merkle=7040,preflight_per_worker=262152,entry_exit_per_worker=4100,
                registry=2176,bounds_ns=500,rehearsal_ns=2500,roots=v['roots'][k],extrema=[-100,100])
    return summary


def trial(base):
    data={}
    for reg in ('integer','raw'):
        e='~' if reg=='integer' else ''
        data[reg]={}
        for k,q in v['roots'].items():
            def op(x,y):return dict(source=x,destination=y,hash=q[y],wall_ns=10,ns=9)
            seq=[e]+[t or e for t in path]
            data[reg][k]=dict(idle=reg,enter=op('',e) if e else None,
                   leave=op(e,'') if e else None,changes=[op(x,y) for x,y in zip(seq,seq[1:])])
    z=a.movement(data,base,path)
    a.require(all(arm['under20'] for b in z.values() for arm in b.values()),'clean')
    for field,value in [('source','bad'),('hash','bad'),('destination','bad'),('wall_ns',3)]:
        x=deepcopy(data)
        x['integer']['embedded']['changes'][3][field]=value
        try:a.movement(x,base,path)
        except (ValueError,AssertionError):continue
        raise RuntimeError('bad mutation passed')
    data['integer']['index']['enter']['wall_ns']=20000000
    data['raw']['index']['changes'][0]['wall_ns']=20000000
    z=a.movement(data,base,path)
    a.require(not z['raw']['index']['under20'] and z['integer']['index']['under20'] and
              not z['integer']['index']['including_boundaries_under20'],'strict maximum')


if __name__=='__main__':
    log=ledger()
    orig=a.validate
    def fixture(it):
        a.require(it is ref,'fixture reference')
        return dict(eligible=True)
    # Deliberately mark a test-only object before exercising the second guard.
    a.require(validate(ref)['eligible'],'arithmetic')
    a.validate=fixture
    try:
        try:a.grid_registry(log,ref,v['source'])
        except (AssertionError,ValueError):pass
        else:raise ValueError('fixture admitted')
        ref['fixture']=False
        a.grid_registry(log,ref,v['source'])
        trial(log)
    finally:
        ref['fixture']=True
        a.validate=orig
    print('Four corrupt transitions and a fixture admission refused. Boundary costs distinguished.')
