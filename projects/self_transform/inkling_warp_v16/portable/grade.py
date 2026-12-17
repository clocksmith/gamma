"""Use only the independently authored scorer. Compare each compressed file with its own full teacher."""
import json
import math
import sys
from pathlib import Path
from statistics import median

from learn import packed
from rows import digest,check
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from score import score,read


def describe(x):
    return {'n':len(x),'sum':sum(x),'median':median(x),'p95':sorted(x)[math.ceil(.95*len(x))-1],'max':max(x)}


def run(dest,compiled,truth):
    check(digest(truth.read_bytes()).hex()=='1392452e528024845404469fd1e5146e3b98a39c8767d1756b4b4f8bd3e23779')
    gold=read(truth)
    sheet=read(dest/'report.json')
    check(digest((dest/'predictions.json').read_bytes()).hex()==sheet['outcome'])
    check(digest((compiled/'ledger.json').read_bytes()).hex()==sheet['ledger'])
    training=read(compiled/'ledger.json')
    jobs=training['jobs']
    values=read(dest/'predictions.json')
    grade=score(gold,values)['arms']
    teacher=values['teacher']
    trace=list(map(json.loads,(dest/'timing.jsonl').read_bytes().splitlines()))
    check(len(trace)==160 and [z['i'] for z in trace]==list(range(320,480)))
    base=values['base']
    findings={}
    compressed={j:min(book['dense_bytes'].values()) for j,book in jobs.items()}
    print('arm  joint   Q1   Q2   same-teacher  gained  lost  files(B)')
    for name,v in values.items():
        correct=grade[name]
        n=correct['joint']
        hits=[i for i,y in gold.items() if v[i]==y]
        g=sum(teacher[i]!=gold[i] for i in hits)
        lost=sum(teacher[i]==gold[i] and v[i]!=gold[i] for i in gold)
        same=sum(v[i]==teacher[i] for i in gold)
        check(n==grade['teacher']['joint']+g-lost)
        info=dict(joint=n,first=correct['first'],second=correct['second'],teacher_agreement=same,
                  disagreements=sum(a!=b for i in gold for a,b in zip(v[i],teacher[i],strict=True)),
                  gains=g,losses=lost,over_base=sum(base[i]!=gold[i] for i in hits),
                  spoiled_base=sum(base[i]==gold[i] and v[i]!=gold[i] for i in gold),jobs=correct['jobs'])
        if name in trace[0]['arms']:
            files={j:t['files'][name]['bytes'] for j,t in jobs.items()}
            t=[x['arms'][name] for x in trace]
            duration={k:describe([x['times'][k] for x in t]) for k in t[0]['times']}
            info.update(bytes=sum(files.values()),host_wall_ns=describe([x['wall'] for x in t]),
                        components_ns=duration,half_or_less_jobs=sum(files[j]*2<=compressed[j] for j in files),
                        meets_size=sum(files.values())*2<=sum(compressed.values()))
        findings[name]=info
        print(name,n,info['first'],info['second'],same,g,lost,info.get('bytes','-'))
    ledger=dict(outcomes=findings,dense_size=describe(list(compressed.values())),
                solve_ns=describe([sum(q['fit_ns'] for q in t['teacher']) for t in jobs.values()]),
                host_ns=training['wall_ns'],files=sheet['ledger'])
    with (dest/'grade.json').open('xb') as file:file.write(packed(ledger))


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions')
    run(*map(Path,sys.argv[1:]))
