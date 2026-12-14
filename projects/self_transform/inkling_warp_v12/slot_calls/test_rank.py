"""Try to fool the gate with invalid hashes, unfair comparisons and damaged factor packets."""
from copy import deepcopy
import sys
import audit_rank as a


def rejects(proc,*args):
    try:proc(*args)
    except (ValueError,KeyError):return
    raise AssertionError('negative control accepted')


def check():
    ix,plan,cases,veto = a.development()
    for name in veto['arms']:
        r = a.read(a.HERE/'outside'/(name+'-score.json'))
        a.require(a.observations(r['results'],cases['dev'])==r['metrics'],name)
    z = deepcopy(r['results'])
    item = next(v for v in z.values() if v['exact'])
    item['title'] = 'f'*64
    rejects(a.observations,z,cases['dev'])
    for key,value in [('observed',[]),('normalized','e'*64),('exact',False),('ended',False),('n',49)]:
        z = deepcopy(r['results'])
        next(v for v in z.values() if v['exact'])[key] = value
        rejects(a.observations,z,cases['dev'])
    good = dict(base=dict(exact=35),examples=dict(exact=39),r4=dict(exact=20),
                r32=dict(exact=40,fit_hits=2889,retention=dict(lost_full=[],lost_binary=[])))
    a.require(a.decide(good,38)['eligible'],'boundary pass')
    for name,k,value in [('r4','exact',21),('r32','fit_hits',2888),('examples','exact',40),
                         ('base','exact',40),('r32','retention',dict(lost_full=[0],lost_binary=[])),
                         ('r32','retention',dict(lost_binary=[0],lost_full=[]))]:
        bad = deepcopy(good)
        bad[name][k] = value
        a.require(not a.decide(bad,38)['eligible'],'boundary failure')
    high = deepcopy(good)
    high['r32']['exact'] = 110
    a.require(not a.decide(high,64)['eligible'] and not a.decide(good,40)['eligible'],'external failure')
    rejects(a.loads,'{"value":0,"value":1}')
    rejects(a.loads,'NaN')


def tensor_checks():
    import rank_factors as rf
    t = rf.t
    t.manual_seed(7081)
    t.set_num_threads(1)
    t.set_grad_enabled(False)
    a.require(rf.tests(),'codec')
    for r in a.RANKS:
        f = {k:(t.randn(r,3072)*.02,t.randn(2304,r)*.03) for k in rf.SITES}
        packed = rf.pack(f,r)
        def meta(raw):return dict(sha=a.sha(raw),bytes=len(raw))
        a.packet(packed,r,meta(packed))
        values = a.loads(a.json.dumps(rf.energy(f)))
        for k in a.SITES:a.spectrum(values[k],r)
        a.factors(packed,r,values)
        for p in (5,149,22012,-1):
            alt = bytearray(packed)
            alt[p] ^= 1
            rejects(a.packet,bytes(alt),r,meta(alt))
        for i in range(96):
            scale = (i+1)/6 if i<6 else a.math.cos(a.math.pi*(i-5)/182)**2
            a.require(a.close(.0016*(4/r)**.25*scale,rf.rate(r,i)),'rate')


if __name__=='__main__':
    check()
    if '--arrays' in sys.argv:tensor_checks()
    print('Outside recount and deliberately corrupted verdicts checked.')
