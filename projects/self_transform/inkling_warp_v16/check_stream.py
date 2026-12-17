"""Regrade the logs, independently recompute the outcome ledger and inspect both packet hashes."""
from argparse import ArgumentParser
from contextlib import redirect_stdout
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess
import sys

from bundle import restore,METHODS
from chronology import digest, order
from metrics import main as measure
from rebuild_open import rebuild
from score import read,score
from verify import MODEL,verify,parse

BASE=Path(__file__).resolve().parent


def match(path,expected):
    assert digest(path.read_bytes())==expected,path.name


def audit(filename,source,output,model_rows=None):
    folder=restore(filename,output)
    live=folder/'stream'
    compiled=folder/'compiled'
    replay=folder/'replay'
    cases=read(source)
    meta,timeline=verify(live,source,capture=False)
    assert read(live/'report.json')==meta
    mode=meta['mode']
    assert filename.name==mode+'.zip'
    live_hash={v.split('  ')[1]:v.split('  ')[0] for v in (live/'checks.sha256').read_text().splitlines()}
    for name in ('monitor.jsonl','events.jsonl','health'):
        match(live/name,live_hash[name])
    numerical=read(live/'replication.json')
    assert numerical['original_calls']==480 and numerical['max_delta']<1e-9
    assert numerical['rechecked_scores']==(4800 if mode=='plain' else 0)
    if mode=='plain':
        assert numerical['regenerated_files']==200
        for _,_,feedback in timeline[300:320]:
            job=cases['cases'][feedback['i']]['job']
            for technique,item in feedback['results'].items():
                for k,pin in enumerate(item['after']):
                    assert live_hash[f'catalog/{job}-{k}-{technique}.bin']==pin
    stream=folder/'work'
    with redirect_stdout(StringIO()):rebuild(stream)
    truth=read(stream/'truth.json')
    label=read(live/'predictions.json')
    assert score(truth,label)==read(live/'grade.json')
    with redirect_stdout(StringIO()):measure(live,source,stream/'truth.json',folder/'report.json',capture=False)
    assert read(folder/'report.json')==read(live/'metrics.json')
    evidence=read(replay/'report.json')
    fit=read(compiled/'ledger.json')
    assert fit['source']==evidence['source']==digest(source.read_bytes())
    assert fit['observations']==evidence['capture']
    pins={row.split('  ')[1]:row.split('  ')[0] for row in (compiled/'files.sha256').read_text().splitlines()}
    assert pins['ledger.json']==evidence['ledger']
    match(compiled/'ledger.json',evidence['ledger'])
    assert set(fit['jobs'])==set(cases['jobs'])
    for j,record in fit['jobs'].items():
        assert set(record['files'])==set(METHODS) and record['all_ns']<60*10**9
        for arm,rec in record['files'].items():
            name=j+'-'+arm+'.bin'
            assert rec['hash']==pins[name]
            b=(compiled/name).read_bytes()
            assert len(b)==rec['bytes'] and digest(b)==pins[name]
            assert sha256(b[:-32]).digest()==b[-32:]
            assert b[12:44].hex()==MODEL
            assert b[44:76].hex()==cases['jobs'][j] and b[76:108].hex()==cases['profile']
            assert b[108:140].hex()==evidence['initial_row']
        assert record['real']==pins[j+'.f64']
    other=read(replay/'other-runtime.json')
    assert other['trials']==180 and other['changes']==400 and other['external']==320
    assert other['baseline']==other['restored']==evidence['initial_row']==evidence['restored_row']
    assert evidence['head_parity']==960 and evidence['max_error']<.002
    assert evidence['repeats']==720 and evidence['cancellations']==360
    if model_rows:
        cmd=['node',str(BASE/'portable/check.mjs'),str(compiled),str(source),str(model_rows),evidence['ledger']]
        assert json.loads(subprocess.check_output(cmd))==other
    match(replay/'predictions.json',evidence['outcome'])
    results=read(replay/'predictions.json')
    assert results['base']==label['base'] and set(results)=={'base','unrounded',*METHODS}
    timed=parse(replay/'timing.jsonl')
    for t,(i,j,idx) in enumerate(order()[320:]):
        v=timed[t]
        assert v['job']==j and v['i']==t+320 and set(v['arms'])==set(METHODS)
        for arm,p in v['arms'].items():
            assert p['bytes']==fit['jobs'][j]['files'][arm]['bytes']
            assert len(p['gap'])==2 and results[arm][idx]==''.join(str(int(q>0)) for q in p['gap'])
            assert sum(p['times'].values())<=p['wall']
    old=read(replay/'grade.json')
    (replay/'grade.json').rename(replay/'recorded.json')
    subprocess.run([sys.executable,'-B',str(BASE/'portable/grade.py'),replay,compiled,stream/'truth.json'],
                   stdout=subprocess.PIPE,check=True)
    assert read(replay/'grade.json')==old
    print(mode,'live', {k:v['joint'] for k,v in read(live/'grade.json')['arms'].items()})
    print(mode,'replayed',{k:v['joint'] for k,v in old['outcomes'].items()})
    print('All event records, grade tables, program headers and digests verified.')
    print('Original checkpoint row replay:', 'verified' if model_rows else 'not requested')


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions')
    p=ArgumentParser(description=__doc__)
    p.add_argument('mode',choices=['plain','cache','retrieve'])
    p.add_argument('--source',type=Path)
    p.add_argument('--rows',type=Path)
    p.add_argument('--out',type=Path)
    a=p.parse_args()
    with TemporaryDirectory() as tmp:
        root=BASE/'receipts/queues'
        audit(root/(a.mode+'.zip'),a.source or root/(a.mode+'.json'),a.out or Path(tmp)/'unpacked',a.rows)
