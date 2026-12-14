"""Measure actual matrices, no prefix, no inference, no assumption about quality."""
from pathlib import Path
import json,sys,os,resource,platform,gc
from hashlib import sha256
from handoff import need,receive
from engine_gqa import Engine,reference
from checked import CLOCK,flat_program
from test_engine import make
import group_ops as g


def order():
    result=[]
    for counts in ('A AB ABC BC C','B BA BCA CA A','C CB CBA BA A','A AC ABC BC B','B BC BAC AC C',
                   'C CA CAB AB A','A AB B','B BA A'):
        result.extend(counts.split()+[''])
    result+=result[:6]
    need(len(result)==50,'step count')
    return result*2


def menu(folder):
    packets={}
    evidence={}
    for slot,(label,axis,mode) in zip('ABC',[('sibling',0,3),('cross',1,3),('real',0,4)],strict=True):
        fit=folder/(label+'-fit.json')
        failed=folder/(label+'-failed.json')
        need(fit.exists()!=failed.exists(),'unknown or inconsistent fit')
        if fit.exists():
            raw=(folder/(label+'.bin')).read_bytes()
            need(sha256(raw).hexdigest()==json.loads(fit.read_bytes())['packet']['sha'],'training record')
        else:raw=make(ord(slot)-65,axis,mode,25)
        need(all(s.axis==axis and s.mode==mode and s.shift==2 for s in g.decode(raw)),'operator')
        packets[slot]=raw
        evidence[slot]=dict(label=label,learned=fit.exists(),digest=sha256(raw).hexdigest(),payload=len(raw))
    return packets,evidence


def run(folder,domain):
    path=os.environ['LIFT']
    ref=json.loads(Path(domain).read_bytes())
    begin=CLOCK()
    data=receive(sys.stdin.buffer,ref)
    need(g.anchors(data)==ref['sha'],'origin')
    ready=CLOCK()
    packets,info=menu(folder)
    states={s:tuple(packets[x] for x in s) for s in sorted(set(order()))}
    need(len({flat_program(q) for q in states.values()})==len(states),'duplicate reference')
    loaded=CLOCK()
    roots=reference(data,path,states.values())
    known={s:roots[flat_program(group)] for s,group in states.items()}
    reg=CLOCK()
    need(len(set(known.values()))==len(known),'unexpected state collision')
    out=dict(origin=ref['sha'],states=known,menu=info,receive_ns=ready-begin,packets_ns=loaded-ready,
             register_ns=reg-loaded,version=sys.version,host=platform.machine(),threads=int(os.environ['OMP_NUM_THREADS']),
             bytes=sum(x.nbytes for x in data.values()),traces=[])
    for both in (False,True):
        gc.collect()
        start=CLOCK()
        engine=Engine(data,path,roots,both)
        out['bits']=engine.vector
        init=CLOCK()
        trace=[]
        source=''
        for wanted in order():
            # The outside timer also includes entering/leaving the lock and dictionary construction.
            tick=CLOCK()
            note=engine.move(states[wanted])
            elapsed=CLOCK()-tick
            need(note['digest']==known[wanted],'reference')
            trace.append(dict(start=source,dest=wanted,wall_ns=elapsed,**note))
            source=wanted
        end=CLOCK()
        final=engine.final()
        need(final==ref['sha'],'closing bytes')
        out['traces'].append(dict(both=both,open_ns=init-start,wall_ns=end-init,close_ns=CLOCK()-end,
                         records=trace,sha=final,leaves=sum(v.nbytes for v in engine.parts.values())))
        del engine
    out.update(total_ns=CLOCK()-begin,peak_raw=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    print(json.dumps(out,sort_keys=True,indent=1))


if __name__=='__main__':run(Path(sys.argv[1]),sys.argv[2])
