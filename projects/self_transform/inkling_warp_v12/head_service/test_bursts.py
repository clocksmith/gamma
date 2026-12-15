"""Reject altered clocks, movement and a chosen best round."""
from audit_bursts import *
from copy import deepcopy


def reject(row,book):
    try:within(row,'M',book)
    except (ValueError,AssertionError):return
    raise AssertionError('damaged record accepted')


def test():
    keys=order()
    require(len(keys)==len(set(keys))==32,'rounds')
    book=stamps()
    pairs=[(-1,0),(0,1),(1,0),(0,-1)]
    row=dict(method='M',storage=dict(live=42467328,packets=12276,exponents=6912,external=0,offsets=0),
            moves=[dict(source=a,target=b,ns=1,digest=h,frames=1+int(a<0))
                   for (a,b),h in zip(pairs,book['roots']['M'],strict=True)],
            ready_ns=30,bf16_ns=50,cold_ns=70)
    row['storage']['hash_frames']=book['hashes']['M']['frames']
    row.update({q+'_ns':10 for q in CLOCK})
    within(row,'M',book)
    reject(dict(row,ready_ns=29),book)
    reject(dict(row,moves=row['moves'][:3]),book)
    reject(dict(row,storage=dict(row['storage'],external=1)),book)
    for j in range(8):
        bad=deepcopy(row)
        bad['storage']['hash_frames'][j][2]-=1
        reject(bad,book)
    altered=deepcopy(row)
    altered['moves'][0]['frames']=1
    reject(altered,book)
    for name in ('M','I'):
        require(byte_cost(book,name)['extra_matched']=={'ready':262984,'bf16':657460,'cold':1051936},
                'extra hash work')
        for segment in book['hashes'][name]['python']:
            bad=deepcopy(book)
            bad['hashes'][name]['python'][segment]+=1
            try:byte_cost(bad,name)
            except (ValueError,AssertionError):continue
            raise AssertionError('byte change undetected')
    row['moves'][0]['digest']='0'*256
    reject(row,book)
    times={v:dict.fromkeys(BILL,95 if v.endswith('M') else 100) for v in keys}
    require(ratio(times,'I')['passed'],'inclusive target')
    times['04-M']['bf16']=96
    require(not ratio(times,'I')['passed'],'every round')
    print('Balance, equal hash input, state pins, time totals, memory and single-round veto checked.')


if __name__=='__main__':test()
