"""Independent storage, reversibility and preflight tests before model use."""
import json,sys,ctypes as c,os,itertools,hashlib
from pathlib import Path
import numpy as np
from enumerate_codes import need,bits,real,LIMIT
from grid import start,valid,spelling,lift,granule,CODES,Coarse,image
from cells_range import WORDS,enum
import expect as ex
import group_ops as gs
from live_menu import menu

ROOT=Path(__file__).resolve().parent
if (ROOT/'src').is_dir():sync=ROOT
else:sync=ROOT.parent
LOAD=lambda name:json.loads(Path(name).read_bytes())
PARAMS=LOAD(sync/'stress/trials.json')
POINTER=c.c_void_p
I=c.c_int
def sha(x):return hashlib.sha256(memoryview(x).cast('B')).hexdigest()


def native(label):
    core=c.CDLL(str(Path(os.environ['IMAGES'])/(label+'.so')))
    core.checked_input.argtypes=(c.c_uint32,POINTER,POINTER)
    core.checked_output.argtypes=(I,I,POINTER)
    core.probe.argtypes=(POINTER,I,I,POINTER,I,POINTER,I,POINTER)
    return core


def scalar(label,core):
    n=I()
    r=I()
    value=c.c_uint32()
    source=WORDS[(WORDS&0x7fffffff)<0x3f800000]
    want,tag=start(source[:,None],label)
    need(len(source)==32512 and len(np.unique(spelling(want,tag,label)))==32512,'domain')
    half=-granule(label)
    ties=0
    for j,u in enumerate(source):
        need(core.checked_input(int(u),c.byref(n),c.byref(r))==1 and
             (n.value,r.value)==(want[j,0],tag[j,0]),'encoding')
        need(core.checked_output(n,r,c.byref(value))==0 and value.value==u,'word')
        ties+=int(r.value==half)
    for sign in (-1,1):
        for n0 in (0,1,2,(1<<CODES[label][1])-1,1<<CODES[label][1]):
            for r0 in (half-1,half,half+1,-1,0,1,-half-1,-half):
                rc=core.checked_output(n0*sign,r0,c.byref(value))
                ok=half<=r0< -half and valid(n0*sign,r0,label)
                need((rc==0)==ok,'boundary')
                if ok:need(core.checked_input(value,c.byref(n),c.byref(r))==1 and
                           n.value==n0*sign and r.value==r0,'tie')
        need(core.checked_input(bits(float(sign)),c.byref(n),c.byref(r))==-1,'cap')
    need(ties>0,'tie set')
    return source,ties


def trial(label):
    core=native(label)
    ide,ties=scalar(label,core)
    ops=PARAMS['ops']
    def apply(raw,seq,allowed=None):
        out=raw.copy()
        op=np.asarray([ops[k] for k,d in seq],dtype='i1')
        sig=np.asarray([d for k,d in seq],dtype='i1')
        stop=np.empty(len(raw),'u1')
        rc=core.probe(out.ctypes.data,len(raw),3,op.ctypes.data,0,sig.ctypes.data,len(seq),stop.ctypes.data)
        if allowed is None:allowed=np.ones(len(raw),dtype=bool)
        need(rc==0 and np.array_equal(stop==0,allowed) and np.array_equal(out[~allowed],raw[~allowed]),'refusal or partial write')
        need(len(np.unique(out[allowed].view('u8')))==int(allowed.sum()),'collision')
        return out
    def predict(n,tag,k):
        a,b,z,x,y,row,pow=ops[k]
        row*=1<<pow
        got=np.stack(lift(n[:,0],n[:,1],np.int64(a),b,z,x*row,y*row,granule(label)),1)
        ok=valid(got,tag,label).all(1)
        return got,spelling(got[ok],tag[ok],label),ok
    counters=[0,0]
    streams=[]
    refused=[]
    for coord,sign,site in itertools.product(range(2),(-1,1),sorted(PARAMS['maxima'])):
        raw=np.full((len(ide),2),bits(sign*PARAMS['maxima'][site]),'u4')
        raw[:,coord]=ide
        n,r=start(raw,label)
        w=raw
        stages=[]
        votes=[]
        remain=np.arange(len(raw))
        prefix=[]
        for k in 'ABC':
            n,ref,ok=predict(n,r[remain],k)
            votes.append(int((~ok).sum()))
            w=apply(w,[(k,1)],ok)[ok]
            remain=remain[ok]
            n=n[ok]
            need(np.array_equal(w,ref),'rounding')
            prefix.insert(0,(k,-1))
            need(np.array_equal(raw[remain],apply(w,prefix)),'prefix return')
            stages.append(sha(w))
        at,tag=start(raw[remain],label)
        zn,_,first=predict(at,tag,'B')
        vn,_,second=predict(zn,tag,'C')
        ok=first&second
        votes.append(int((~ok).sum()))
        bc=apply(w,[('C',-1),('B',-1),('A',-1),('B',1),('C',1)],ok)[ok]
        remain=remain[ok]
        need(np.array_equal(bc,spelling(vn[ok],tag[ok],label)) and
             np.array_equal(bc,apply(apply(raw[remain],[('B',1)]),[('C',1)])),'peel')
        need(np.array_equal(raw[remain],apply(bc,[('C',-1),('B',-1)])),'base')
        need(np.all(abs(ide[np.setdiff1d(np.arange(len(raw)),remain)].view('f4'))>19/32),'reject inside actual peak')
        refused.append(votes)
        streams.append(stages+[sha(bc),sha(raw)])
        for k in ('limit','reverse'):
            origin,_=start(raw,label)
            # Restrict to tiny sources. Moving arbitrary BF16 inputs near
            # magnitude 1 outside the declared domain must be rejected.
            tiny=(ide&0x7fffffff)<bits(2.**-23)
            u=apply(raw[tiny],[(k,1)])
            _,dest,ok=predict(origin[tiny],r[tiny],k)
            need(ok.all(),"tiny range")
            need(np.array_equal(u,dest) and np.array_equal(apply(u,[(k,-1)]),raw[tiny]),'sign')
            counters[int(k=='limit')]+=int(np.sum((u[:,coord]^ide[tiny])>>31))
    need(min(counters)>0,'both signs')
    # An invalid final lane must veto the whole transaction.
    d={i:np.zeros((32,3072),dtype='f4') for i in gs.SITES}
    d[23][-1,7*384+127]=(LIMIT-1)/LIMIT
    q=ops['limit']
    a,b,z,x,y,row,s=q
    packet=gs.encode(tuple(gs.Step(i,0,3,s,bytes([255])*288+bytes([abs(row)])*96,
                 bytes(v&255 for v in (a,b,z,x,y))*192) for i in d))
    e=Coarse(d,label,packet)
    try:e.move((packet,))
    except OverflowError as err:
        need([q[1] for q in err.args[0].values()]==[0,0,1] and e.good and not e.stack
             and gs.anchors(d)==e.origin,'preflight')
    else:raise AssertionError('range error')
    return dict(source=len(ide),ties=ties,attempts=len(ide)*len(streams),refusals=refused,paths=streams,
                    crossings=counters,refused=e.origin)


def matrices():
    from handoff import receive
    programs=menu(sync/'generation/functions-run',sync/'punctuation/images.json')
    all=receive(sys.stdin.buffer,LOAD(sync/'response/domain.json'))
    old=[json.loads(s) for s in (sync/'range/matrices.jsonl').read_text().splitlines()]
    need(gs.anchors(all)==old[0]['origin'],'model')
    print(json.dumps(old[0],sort_keys=True),flush=True)
    for label,(b,s) in CODES.items():
        for arm in ('A','Q'):
            params=ex.spec(arm,programs)
            expect={}
            for i,w in all.items():
                out=image(w,label,arm,params[i])
                expect[str(i)]=[sha(out),int((out.view('u4')!=w.view('u4')).sum())]
                del out
            runner=Coarse(all,label,programs[arm])
            rec=runner.move((programs[arm],))
            need(rec['total'][:3]==[0,0,0] and rec['parameters']==(22344 if arm=='A' else 80640),'movement')
            for i,w in all.items():
                need(expect[str(i)]==[sha(w),rec['site'][str(i)][3]],'live')
            if s==23:
                saved=next(a for a in old[1:] if a['bits']==b)
                need(rec=={k:v for k,v in next(z for z in saved['log'] if z['state']==arm).items() if k!='state'},'prior')
            back=runner.move(())
            need(back['sha']==old[0]['origin']==gs.anchors(all),'undo')
            print(json.dumps(dict(label=label,arm=arm,expected=expect,live=rec,undo=back),sort_keys=True),flush=True)


if __name__=='__main__':
    if sys.argv[1:]==['--trials']:
        print(json.dumps({q:trial(q) for q in ('s23','s16','s9')},sort_keys=True,indent=1))
    elif sys.argv[1:]==['--weights']:matrices()
    else:raise ValueError('mode')
