"""Account for calibration separately from per-query extraction and decision costs."""
import json,math
from pathlib import Path
from collections import Counter
from score import read_lines,decode
def main():
    tr=list(read_lines(Path('trace.jsonl')))
    previous=list(read_lines(Path('../facts/trace.jsonl')))
    layout=decode(Path('layout.json').read_text())
    assert tr[0]['threads']==previous[0]['threads']==6
    assert tr[0]['version']==previous[0]['version']
    assert [r['sha'] for r in tr if 'sha' in r]==[r['sha'] for r in previous if 'sha' in r]
    assert len(tr)==len(layout)+5
    for i,(batch,r) in enumerate(zip(layout,tr[5:],strict=True)):
        assert r['event']=='probed' and r['batch']==i
        assert all(r[k]==v for k,v in batch.items())
        assert math.isfinite(r['seconds']) and r['seconds']>0
    def summarize(rec):
        return {k:sum(x[k] for x in rec) for k in ('n','tokens','nodes','seconds')}
    output={}
    for task in ('S1','S2','S3','S4'):
        fit=summarize([r for r in tr[5:] if r['task']==task])
        val=summarize([r for r in previous[5:] if r['task']==task])
        assert val['n']*3==fit['n']*2
        output[task]=dict(preparation=fit,validation=val)
    assert sum(r['preparation']['n'] for r in output.values())==624
    print(json.dumps(dict(tasks=output,preparation=summarize(tr[5:]),
                 validation=summarize(previous[5:]),peak_rss_kib=max(r['rss_kib'] for r in tr)),indent=2))
if __name__=='__main__':main()
