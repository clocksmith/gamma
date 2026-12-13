"""The 100 transitions exercise a single readout. SHA references never restore weights."""
import time
import torch as t
from bitcode import (D,IDS,digest_tensor,expanded,pack,partition,reference,
                     selected_sha,toggle,xor_packet)


def validate_packets(head,root,packet):
    mark=time.monotonic()
    init=selected_sha(head)
    changed=reference(head,root,packet)
    invalid=[packet[:57],packet[:64],packet+b'\x00',packet[:-1]+bytes([packet[-1]^1])]
    for x in invalid:
        try:
            toggle(head,root,x,init,changed)
        except ValueError:
            pass
        else:
            raise RuntimeError('bad packet accepted')
        if selected_sha(head)!=init:
            raise RuntimeError('partial write')
    if init==changed:
        raise RuntimeError('null program')
    return dict(count=len(invalid),before=init,expected=changed,seconds=time.monotonic()-mark)


def exercise(head,root,packet,emit):
    include=validate_packets(head,root,packet)
    before=time.monotonic()
    parts=partition(root,packet)
    def references(parts):
        return {j:reference(head,root,xor_packet(root,parts,j)) for j in range(8)}
    known=references(parts)
    assert known[7]==include['expected'] and len(set(known.values()))==8
    # Table of hashes from base bytes plus public actions. No materialized matrices.
    emit('component_pins',sha=known,preparation_s=time.monotonic()-before,
         component_bytes=sum(map(len,parts)),check_bytes=32*len(known),invalid=include)
    paths=[1,3,7,6,4,0,7,3,1,0]*10
    transitions=[]
    active=0
    for step,destination in enumerate(paths):
        start=time.perf_counter_ns()
        op=active^destination
        code=packet if op==7 else parts[op.bit_length()-1]
        assert op in [1,2,4,7]
        row=toggle(head,root,code,known[active],known[destination])
        row.update(initial=active,final=destination,step=step+1,elapsed_ns=time.perf_counter_ns()-start)
        active=destination
        transitions.append(row)
    assert active==0
    elapsed=sorted(x['elapsed_ns'] for x in transitions)
    emit('verification',n=len(elapsed),median_ns=(elapsed[49]+elapsed[50])/2,
         p90_ns=elapsed[89],maximum_ns=elapsed[-1],below20=sum(v<20000000 for v in elapsed))

    # Second check with pairwise overlapping masks and no privileged B,C ordering.
    before=time.monotonic()
    positions=t.arange(D).unsqueeze(0)%3
    whole=expanded(root,packet)
    overlapping=[pack(root,whole&(positions!=j)) for j in range(2)]+[packet]
    cross=references(overlapping)
    traces=[]
    for dest in [1,3,7,6,4,0]:
        op=active^dest
        trace=toggle(head,root,overlapping[op.bit_length()-1],cross[active],cross[dest])
        traces.append(dict(initial=active,final=dest,**trace))
        active=dest
    if active!=0 or digest_tensor(head)!=root:
        raise RuntimeError('root mismatch')
    emit('overlap',sha=cross,transitions=traces,seconds=time.monotonic()-before)
    return transitions
