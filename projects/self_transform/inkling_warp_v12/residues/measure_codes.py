"""Non-model checks plus a private stream driver for numerical effects only."""
import json,hashlib,sys
from pathlib import Path
import numpy as np
from enumerate_codes import need,bits,F,LIMIT
import group_ops as gs
import site_runtime as rt
import expect
import live_menu as menu

ROOT=Path(__file__).resolve().parent.parent
def read(p):return json.loads(Path(p).read_bytes())
def load():
    return menu.menu(ROOT/'generation/functions-run',ROOT/'punctuation/images.json')


def entry(data,packets,mode,states,stream=False):
    e=rt.Sites(data,mode)
    out={}
    for name in states:
        seq=tuple(packets[n] for n in name)
        try:notes=expect.reference(data,name,packets,mode)
        except ValueError as err:
            if str(err) not in ('intermediate','range'):raise
            notes=None
        try:land=e.move(seq)
        except OverflowError as ex:
            need(e.origin==gs.anchors(e.data),'write after rejection')
            out[name]=dict(rejected=ex.args[0])
            continue
        need(notes is not None,'reference overflow not detected')
        for i,a in data.items():
            q=notes[str(i)]
            need(q['digest']==hashlib.sha256(memoryview(a).cast('B')).hexdigest(),'image '+str((mode,name,i)))
            need(land['site'][str(i)][:4]==[0,0,q['skipped'],q['changed']],'agreement')
        clear=e.move(())
        need(clear['sha']==e.origin,'original')
        out[name]=dict(stats=notes,install=land,undo=clear)
    path=[]
    if stream and not any('rejected' in item for item in out.values()):
        for k in ('A','AB','ABC','BC','C','','B','BA','A',''):
            q=e.move(tuple(packets[s] for s in k))
            need(q['sha']==(out[k]['install']['sha'] if k else e.origin),'active chain')
            path.append(dict(wanted=k,**q))
    return dict(domain=mode,singles=out,path=path,root=e.origin)


def sample():
    rng=np.random.default_rng(87814)
    data={}
    for i in gs.SITES:
        a=rng.integers(0,0x3d80,(32,3072),dtype=np.uint32)
        a[4,:]=rng.integers(0x3300,0x3800,3072,dtype=np.uint32)
        a<<=16
        a|=rng.integers(2,size=a.shape,dtype=np.uint32)<<31
        a[:1,:6]=np.array([0,0x10000,0x80000000,0x80010000,0x33ff0000,0x3a400000],dtype=np.uint32)
        data[i]=a.view('f4')
    return data


def negative(packets):
    a=sample()
    baseline=rt.Sites(a,3)
    def reject(eng,seq,err):
        start=gs.anchors(eng.data)
        try:eng.move(seq)
        except err:pass
        else:raise RuntimeError('bad program accepted')
        need(start==gs.anchors(eng.data) and eng.good and not eng.stack,'partial write')
    A=packets['A']
    tests=[(A[:-1],),(A,A),(A,packets['U']),(A,packets['B'],packets['C'],packets['T']),
           (A+bytes(1),),(bytearray(A),),()]
    for q in tests:reject(baseline,q,ValueError)
    from test_engine import letter
    problem=letter()
    n=0
    for style in (2,3):
        for u in (0x7f800000,0x7fc90000,bits(2.),bits(257/F),bits((LIMIT-1)/F)):
            x=sample()
            x[23].view('u4')[0,0]=u
            e=rt.Sites(x,style)
            reject(e,(problem,),OverflowError)
            n+=1
        # The first instruction takes the fine code to the boundary. A second
        # opposite shift would hide this overflow if only the final state mattered.
        steps=tuple(gs.Step(i,0,0,0,bytes(288)+bytes([1]*96),bytes((0,0,0,255,0))*gs.BANDS)
                    for i in gs.SITES)
        reject(e,(problem,gs.encode(steps)),OverflowError)
        n+=1
    return dict(malformed=len(tests),domain=n)


def check():
    packets=load()
    data=sample()
    info=[]
    root=gs.anchors(data)
    for mode in range(4):
        s=entry(data,packets,mode,('A','B','C','T','Q','U','AB','BA','ABC','BC'),True)
        need(s['root']==root==gs.anchors(data) and len(s['path'])==10,'test chain')
        info.append(dict(mode=mode,hashes=[z['install']['sha'] for z in s['singles'].values()],
                         peel=s['path'][3]['sha'],removed=s['path'][3]['operations']))
    print(json.dumps(dict(tests=info,base=root,rejected=negative(packets)),indent=1,sort_keys=True))


def full():
    from handoff import receive
    packets=load()
    data=receive(sys.stdin.buffer,read(ROOT/'response/domain.json'))
    root=read(ROOT/'inference/full.json')['base']
    need(root==gs.anchors(data),'matrix identity')
    print(json.dumps(dict(event='start',origin=root,packets={k:gs.sha(q).hex() for k,q in packets.items()})),flush=True)
    for mode in range(4):
        states=['A','B','C','T','Q','U']
        if mode>=2:states+=['AB','BA','ABC','BC']
        result=entry(data,packets,mode,states,mode>=2)
        need(root==gs.anchors(data),'final root')
        print(json.dumps(result,sort_keys=True,allow_nan=False),flush=True)


if __name__=='__main__':
    if sys.argv[1:]==['--test']:check()
    elif sys.argv[1:]==['--weights']:full()
    else:raise ValueError('choose --test or --weights')
