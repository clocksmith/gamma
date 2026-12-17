"""Freeze all ordinary code decisions without grading the later requests."""
from time import perf_counter_ns
START=perf_counter_ns()
from pathlib import Path
import sys,resource,datetime,platform

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'runner'))
from prepare import digest,ids,read,save
import ordinary


def check(book):
    receipt=read(HERE/'timing.json')
    cost=(datetime.datetime.fromisoformat(receipt['finish_utc'])-
          datetime.datetime.fromisoformat(receipt['start_utc'])).total_seconds()
    assert cost==receipt['elapsed_seconds']<=receipt['budget_seconds']==1200
    assert receipt['sha256']==receipt['files']['ordinary.py']['sha256']
    assert set(receipt['files'])=={'ordinary.py','feedback.json','check.py','checks.json'}
    for name,item in receipt['files'].items():
        raw=((book if name=='feedback.json' else HERE)/name).read_bytes()
        assert len(raw)==item['bytes'] and digest(raw)==item['sha256']
    assert digest((book/'queue.json').read_bytes())=='9d550ae124a177a7aaa433643b030c6bd9bff7874caeadb8bcbf19a471f11992'
    rows=read(book/'queue.json')['items']
    assert [r['id'] for r in rows]==ids()
    assert read(book/'feedback.json')['items']==rows[:320]
    assert all(('after' in row)==(i<320) for i,row in enumerate(rows))
    return rows,receipt


def run(book,target):
    rows,receipt=check(book)
    loaded=perf_counter_ns()
    answers={}
    times=[]
    for row in rows:
        t=perf_counter_ns()
        answer=ordinary.predict(row['job'],row['text'])
        times.append(perf_counter_ns()-t)
        assert answer in ('00','10','01','11')
        answers[row['id']]=answer
    finished=perf_counter_ns()
    assert all(answers[r['id']]==r['after']for r in rows[:320])
    assert all(answers[r['id']]==ordinary.predict(r['job'],r['text']) for r in reversed(rows))
    verified=perf_counter_ns()
    target.mkdir()
    result=save(target/'answers.json',answers)
    report=dict(solver=receipt['sha256'],queue=digest((book/'queue.json').read_bytes()),answers=result,
                count=len(rows),teaching=320,order_repeat=True,host=platform.machine(),system=sys.platform,
                python=sys.version,preparation_s=receipt['elapsed_seconds'],source_bytes=receipt['bytes'],
                measured_ns=dict(import_and_validation=loaded-START,total_inference=finished-loaded,
                reverse_recheck=verified-finished,per_item=times),maxrss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                maxrss_unit='bytes' if sys.platform=='darwin' else 'KiB')
    print(len(rows),result,save(target/'execution.json',report))


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions')
    run(*map(Path,sys.argv[1:]))
