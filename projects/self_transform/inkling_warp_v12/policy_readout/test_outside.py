"""CPU-only negative tests and independent recovery for every code and template."""
import sys,json,tempfile
from pathlib import Path
import numpy as np
import outside as pc
import run_outside as run
import audit_outside as audit
from policy_data import render,corpus,TK,digest
from check_policy import pointwise


def bad(fn,*a):
    try:fn(*a)
    except (ValueError,TypeError,OverflowError):return
    raise AssertionError('accepted invalid input')


def fixture():
    p=Path(sys.argv[1])
    from tokenizers import Tokenizer
    pc.need(digest(p.read_bytes())==TK,'vocabulary')
    data,qs,index=run.prompts(Tokenizer.from_file(str(p)))
    pc.need(index==json.loads(Path('policies.json').read_bytes()),'pinned prompts')
    layout=run.layout(qs)
    pc.need(sum(len(g) for g in qs.values())==96 and sum(len(z) for z in layout.values())==12,'features')
    return data,layout


def test(data,layout):
    for i in range(4):
        for j in range(4):
            z=pc.assemble(render(i,None),render(None,j))
            pc.need(z==render(i,j) and pointwise(z,i,j)['passed'],'assembly')
    bad(pc.assemble,'bad',render(None,0))
    bad(pc.assemble,render(0,None),render(0,None))
    bad(pc.dense,np.ones((16,pc.D)),[0,1,2,3]*4)
    bad(pc.fit,np.ones((16,pc.D)),['bad']*16,'A',3)
    rng=np.random.default_rng(7553)
    h={k:rng.normal(size=(len(v)*8,pc.D)).astype('f4') for k,v in layout.items()}
    with tempfile.TemporaryDirectory() as folder:
        run.DST=Path(folder)
        for bits in (3,32):
            out=run.fit_all(h,data,bits)
            for skill in 'AB':
                q=(run.DST/f'{skill}{bits}.bin').read_bytes()
                bad(pc.decode,q[:-1])
                bad(pc.decode,b'X'+q[1:])
                for index in (0,4,5,6,7,8):
                    r=q[:index]+b'\xff'+q[index+1:-32]
                    bad(pc.decode,r+pc.sha(r))
                r=q[:16]+b'\0\0\x80\x7f'+q[20:-32]
                bad(pc.decode,r+pc.sha(r))
                if bits==3:
                    r=q[:32]+b'\0'*4+q[36:-32]
                    bad(pc.decode,r+pc.sha(r))
                bad(pc.decode,q[:-32]+b'X'+pc.sha(q[:-32]+b'X'))
            for packets in layout.values():
                for v in packets:v['seconds']=1.0
            msg=audit.assess(out,bits,run.DST,h,layout)
            pc.need(len(msg['scores'])==4,'all tests')
            out['predictions']['joint']['body'][3]='bad'
            bad(audit.assess,out,bits,run.DST,h,layout)
    print('PC12 readouts, all 16 compositions, four feature routes, two decoders and malformed cases passed')


if __name__=='__main__':
    data,layout=fixture()
    if sys.argv[2:]==['--layout']:print(json.dumps(layout,indent=1,sort_keys=True))
    else:
        pc.need(sys.argv[2:]==[] and json.loads(Path('outside-layout.json').read_bytes())==layout,'unchanged prompts')
        test(data,layout)
