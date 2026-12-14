"""Exclusive deployment timing, including membership check and post-write hash."""
import os,sys,resource,platform,json,gc
from pathlib import Path
from handoff import receive,need
from checked import CLOCK,flat_program
from measure_gqa import order
from live_menu import menu
import group_ops as gs
from fine_cpu import Fine


def single():
    trail=[]
    for j in range(10):
        order='AQU'
        m=j%3
        for k in order[m:]+order[:m]:trail.extend([k,''])
    return trail


def stream(engine,states,trail,both):
    gc.collect()
    engine.full=both
    records=[]
    previous=''
    start=CLOCK()
    for dest in trail:
        tick=CLOCK()
        note=engine.move(states[dest])
        ns=CLOCK()-tick
        records.append(dict(**note,wall_ns=ns,start=previous,dest=dest))
        previous=dest
    end=CLOCK()
    clean=engine.final()
    return dict(records=records,wall_ns=end-start,closing_ns=CLOCK()-end,both=both,final=clean)


def run():
    need(sys.argv[1:]==['--registered'],'mode')
    source=CLOCK()
    data=receive(sys.stdin.buffer,json.loads(Path('domain.json').read_bytes()))
    start=CLOCK()
    packets=menu(Path('functions-run'),'images.json')
    proof=[json.loads(row) for row in Path('observed.jsonl').read_text().splitlines()]
    original=proof[0]['origin']
    need(original==gs.anchors(data),'root')
    tags=sorted(set(order()+single()))
    states={q:tuple(packets[k] for k in q) for q in tags}
    menu_digests={k:gs.sha(v).hex() for k,v in packets.items() if k in 'ABCQU'}
    need(all(proof[0]['packets'][k]==v for k,v in menu_digests.items()),'packet')
    ready=CLOCK()
    owner=Fine(data,states.values())
    need(owner.vector==512,'vector width')
    images={s:owner.images.get(flat_program(seq)) for s,seq in states.items()}
    roots={s:owner.roots.get(flat_program(seq)) for s,seq in states.items()}
    prior=proof[-1]
    need(prior['domain']==3 and images['']==original and all(
             images[s]==prior['singles'][s]['install']['sha'] for s in 'A B C AB BA BC ABC Q U'.split()),'earlier reference')
    failed={k:owner.refused[flat_program(seq)] for k,seq in states.items() if flat_program(seq) in owner.refused}
    info=dict(original=original,descriptions=menu_digests,states=roots,flat=images,reg_errors=failed,
              version=sys.version,arch=platform.machine(),bits=owner.vector,os=platform.system(),
              receive_ns=start-source,prepare_ns=ready-start,register_ns=owner.register_ns,
              open_ns=owner.open_ns,threads=int(os.environ['OMP_NUM_THREADS']),
              live_bytes=sum(a.nbytes for a in data.values()),tree_bytes=sum(x.nbytes for x in owner.parts.values()))
    if not failed:
        info['runs']=[stream(owner,states,order(),False),stream(owner,states,order(),True),
                      stream(owner,states,single(),False)]
    info.update(peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,elapsed_ns=CLOCK()-source)
    print(json.dumps(info,sort_keys=True,indent=1))


if __name__=='__main__':run()
