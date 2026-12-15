"""Constructed clocks check accounting algebra and exclusions. No timing evidence."""
from scope import measure,report,ARMS,BILLS


def rejected(f):
    try:
        f()
    except ValueError:
        return
    raise AssertionError('invalid input accepted')


def test():
    assert measure(100_000_000,98_000_000,2_000_000)['short_ms']==1
    assert measure(100,98,3)['short_ms']==0
    assert measure(100,99,4)['share']==0.05
    for tup in ((100,101,1),(100,10,11),(1,0,0),(0,0,0)):
        rejected(lambda:measure(*tup))
    records={f'{n:02d}-{a}':dict(method=a,ready_ns=100,bf16_ns=101,cold_ns=105,inference_ns=98,
        projection=dict(calls=7,steps=1,seconds=3e-9),work=dict(output_ids='same'))
        for a in ARMS for n in range(1,9)}
    t={k:dict(total_s=8*v/1e9,median_ms=v/1e6,max_ms=v/1e6)
       for k,v in zip((*BILLS,'inference','projections'),(100,101,105,98,3),strict=True)}
    data=dict(per_turn=records.copy(),arms={a:dict(timing=t) for a in ARMS},all_tokens_same=True)
    assert report(data,records)['arms']['I']['ready']['enough']==8
    one=records['03-F']
    one['work']['output_ids']='different'
    assert not report(data,records)['comparable']
    one['work']['output_ids']='same'
    one['projection']['calls']=6
    rejected(lambda:report(data,records))
    one['projection']['calls']=7
    one['bf16_ns']+=1
    rejected(lambda:report(data,records))
    records.pop('04-L')
    rejected(lambda:report(data,records))
    print('Threshold equality, impossible timings, token mismatch, counts and missing rounds checked.')


if __name__=='__main__':test()
