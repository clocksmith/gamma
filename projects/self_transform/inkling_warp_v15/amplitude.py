"""A minimal counterexample search for the post-hoc Arm V observation."""
import json
import math
from pathlib import Path
import resource
import sys
from time import perf_counter

import visits
from mask import HERE,Resident,attach,check,emit,runtime,rows,source,sha


def main(out):
    runtime('st15_amplitude','dev-prompts,retain')
    start=perf_counter()
    tok=attach()
    session=Resident(tok)
    data=rows(tok,'dev')
    source_scale=visits.scale
    old=[x for x in map(json.loads,(HERE/'receipts/visits01.jsonl').read_text().splitlines())
         if x.get('arm')=='e101']
    ref={q['event']:q['sha'] for q in old if q['event'] in ('decode','active')}
    gains=dict(e101=None,peak=math.sqrt(1.5),mean=math.sqrt(2/3))
    def scale(key,slot,family):
        if gains[key] is None:
            return source_scale(key,slot,family)
        return gains[key] if 6<=slot<42 else 1.
    emit(event='plan',gains=gains,ref=ref,source=sha(source()))
    try:
        visits.scale=scale
        for arm in gains:
            with visits.activate(session,arm,source()) as calls:
                facts=session.facts()
                emit(event='active',arm=arm,**facts)
                session.decode(data,arm,out)
            if arm=='e101':
                check(facts['sha']==ref['active'] and
                      sha((out/'e101.predictions').read_bytes())==ref['decode'],'drift')
            session.verify(arm,full=True)
            emit(event='count',arm=arm,**calls)
    finally:
        visits.scale=source_scale
    peak=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    check(peak<52*2**20 and perf_counter()-start<21*60,'limit')
    emit(event='complete',seconds=perf_counter()-start,peak_kib=peak,count=3)


if __name__=='__main__':
    main(Path(sys.argv[1]).resolve())
