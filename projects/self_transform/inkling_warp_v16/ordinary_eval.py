"""Run a pre-frozen solver using only the two questions' job ID and item text."""
from pathlib import Path
import json
from time import perf_counter_ns as now
import platform
import resource
import sys
import statistics

from chronology import digest, packed, order


def run(stream, dest, pin):
    code = Path(__file__).parent / "ordinary.py"
    start=now()
    source=code.read_bytes()
    assert len(pin)==64 and digest(source)==pin
    rows=json.loads(stream.read_bytes())
    assert [(r['turn'],r['job'],r['id']) for r in rows]==list(order())
    assert sum('after' in r for r in rows)==320
    load=now()
    import ordinary
    assert Path(ordinary.__file__).resolve()==code.resolve()
    predict=ordinary.predict
    ini=now()
    pred={}; t=[]
    for r in rows:
        a=now()
        value=predict(r['job'],r['text'])
        b=now()
        assert value in ('00','01','10','11')
        pred[r['id']]=value
        t.append(b-a)
    end=now()
    assert len(pred)==480
    # The first 320 were available during preparation. Never treat these as online responses.
    fits=sum(pred[r['id']]==r['after'] for r in rows[:320])
    answers=packed({'rule':pred})
    report=dict(system=platform.system(),cpu=platform.machine(),python=platform.python_version(),
        solver_hash=pin,source_bytes=len(source),fit_agreement=fits,setup_ns=ini-start,
        code_load_ns=ini-load,total_ns=end-start,peak_rss_native=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        predict_ns=sum(t),final_ns=sum(t[320:]),final_median_ns=statistics.median(t[320:]),
        final_p95_ns=sorted(t[320:])[151],order_hash=digest(packed(list(order()))),
        predictions=digest(answers))
    dest.mkdir()
    (dest/'predictions.json').write_bytes(answers)
    (dest/'ledger.json').write_bytes(packed(dict(report,wall_ns=t)))
    print(json.dumps(report,sort_keys=True))


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions')
    run(*map(Path,sys.argv[1:3]),sys.argv[3])
