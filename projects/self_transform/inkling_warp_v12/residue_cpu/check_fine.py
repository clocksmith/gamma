"""A checked execution on a mixed three-site fixture plus attacks at one site only."""
import json
from pathlib import Path
import numpy as np
from program12 import require as need,anchors
from checked import flat_program,independent_tree
from fine_cpu import Fine
from guard_device import build,TRAIL,REFUSED
from live_menu import menu
import group_ops as gs


def example():
    pattern=np.arange(16384,dtype='u4')<<16
    stack=np.concatenate([pattern,pattern|0x80000000])
    data={}
    t=json.loads(Path('trials.json').read_bytes())
    for k in gs.SITES:
        a=np.zeros((168+24,8,3,128),dtype='u4')
        for j in range(4):
            plane=a[j*32:j*32+32]
            plane[:,:,j//2]=stack.reshape(32,8,128)
            plane[:,:,1-j//2].view('f4')[:]=(1-2*(j%2))*t['maxima'][str(k)]
        if k==23:a[-1,-1,0,-1]=0x80000000
        data[k]=a.reshape(-1,3072).view('f4')
    packets=build(t)
    for tag in 'XDEJ':
        packets[tag]=gs.encode(tuple(gs.Step(v.site,v.axis,v.mode,v.shift,v.rows[:295]+v.rows[-1:]+bytes(88),v.factors)
            for v in gs.decode(packets[tag])))
    return data,packets


def reject(s,action,error):
    before=(anchors(s.arrays),s.active,s.sha)
    try:action()
    except error:pass
    else:raise ValueError('expected pre-commit failure')
    need(before==(anchors(s.arrays),s.active,s.sha),'touched after rejection')


def check():
    data,packets=example()
    choices={name:tuple(packets[k] for k in name) for name in dict.fromkeys(TRAIL)}
    s=Fine(data,choices.values())
    need(set(s.refused)=={flat_program(choices[k]) for k in REFUSED},'rejection list')
    for d in s.refused.values():need([x[1] for x in d.values()]==[0,0,1],'last site only')
    hashes=[]
    for key in TRAIL:
        seq=choices[key]
        if key in REFUSED:
            reject(s,lambda:s.move(seq),OverflowError)
        else:
            rr=s.move(seq)
            need(rr['digest']==independent_tree(data) and anchors(data)==s.images[flat_program(seq)],'differential')
            hashes.append(rr['digest'])
    root=s.final()
    for raw in [(b'broken',),[bytearray(packets['A'])],(packets['A'],packets['A']),(),
                (packets['A'],packets['C'],packets['B']),[packets['A'],packets['C']]]:
        reject(s,lambda:s.move(raw),ValueError)
    # A one-word change in a third head is outside the edited set.
    # A source rehash must nevertheless fail before committing any part.
    s.full=True
    data[11].view('u4')[0,256]^=1
    reject(s,lambda:s.move(choices['A']),RuntimeError)
    need(not s.healthy,'external writer')
    # An actual small-packet LoRA and U both see the old exception and
    # a larger weight in each position. Keep the admitted magnitude below 1.
    del s,data
    data,_=example()
    more=menu(Path('functions-run'),'images.json')
    subset=[]
    for k in gs.SITES:
        a=data[k][:32]
        a.view('u4')[np.abs(a)>=1.]=0
        data[k]=a
    # Interleaved cross-group pairing. Check both common prefixes.
    alt=gs.encode(tuple(gs.Step(q.site,1,3,q.shift,q.rows,q.factors) for q in gs.decode(packets['B'])))
    plans={'A':(packets['A'],),'AB':(packets['A'],alt),'B':(alt,),'BA':(alt,packets['A']),
           '':(),'Q':(more['Q'],),'U':(more['U'],)}
    second=Fine(data,plans.values(),both=True)
    for name in ['A','AB','B','BA','A','','Q','','U','']:
        result=second.move(plans[name])
        need(independent_tree(data)==result['digest'] and second.images[flat_program(plans[name])]==anchors(data),
             'alternate mapping')
        subset.append(result['digest'])
    print(json.dumps(dict(root=root,paths=hashes,rejected=sorted(REFUSED),second=second.final(),extra=subset,
                          malformed=6,external=True,bits=second.vector),indent=1,sort_keys=True))


if __name__=='__main__':check()
