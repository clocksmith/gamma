"""Audit the larger peer from recorded answers and the frozen inputs. No server is required."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
import argparse
import json
import math
import re
import sys

from prompts import request, schedule, compact, stamp
from study import PIN, ENGINE, WEIGHTS
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from chronology import order
from score import score,read,unique_object

CLOSURE='5f089e8d320593a6fb972767d67c6e652be225d8a390bbc687abd8e0a6240743'
TRUTH='1392452e528024845404469fd1e5146e3b98a39c8767d1756b4b4f8bd3e23779'
OPTIONS=['--offline','--no-ui','-np','1','-c','8192','-b','1024','-ub','512','-ngl','all',
         '--fit','off','--no-context-shift','-cram','4096','-t','8']


def parse(path):
    return [json.loads(b,object_pairs_hook=unique_object) for b in path.read_bytes().splitlines()]


def dist(values):
    v=sorted(values)
    assert v and all(math.isfinite(x) and x>=0 for x in v)
    return dict(count=len(v),total=sum(v),median=median(v),p95=v[math.ceil(.95*len(v))-1],peak=v[-1])


def prediction(s):
    fields=re.fullmatch(' (Yes|No)\\n2[.] (Yes|No)',s)
    return ''.join('01'[v=='Yes'] for v in fields.groups()) if fields else None


def arm_stats(replies):
    result=dict(n=len(replies),guard_activity=sum(v['before']!=v['provider'] for v in replies),
                malformed=sum(v['votes'] is None for v in replies))
    for k in ('wall','remote','generated','tokens','cached'):
        if all(isinstance(v[k],int) and v[k]>=0 for v in replies):
            result[k]=dist([v[k] for v in replies])
    for k in ('prompt_n','predicted_n','cache_n','prompt_ms','predicted_ms'):
        if all(k in v['timings'] for v in replies):
            result[k]=dist([v['timings'][k] for v in replies])
    result['first_arm_ns']=dist([v['wall'] for v in replies if not v['n']%2])
    result['second_arm_ns']=dist([v['wall'] for v in replies if v['n']%2])
    return result


def verify(folder,book,trial):
    assert stamp(book.read_bytes())==PIN
    src=read(book)
    assert len(src['items'])==480 and len(src['feedback'])==320
    order0=order()
    assert [j for _,j,_ in order0]==[x[0] for x in src['items']]
    assert (folder/'health').read_text().strip()=='ok' and (folder/'status').read_text().strip()=='0'
    files=['events.jsonl','monitor.jsonl','health']
    checks=dict((s,h) for h,s in [x.split('  ') for x in (folder/'checks.sha256').read_text().splitlines()])
    for name in files:
        assert checks[name]==stamp((folder/name).read_bytes())
    events=parse(folder/'events.jsonl')
    monitor=parse(folder/'monitor.jsonl')
    seq=list(schedule(src,trial))
    assert len(seq)==(4 if trial else 320)
    assert [v['event'] for v in events]==['setup','verified','ready']+['decision']*len(seq)+['done','closed','complete']
    start,first,ready=events[:3]
    done,closed,final=events[-3:]
    assert all(y['elapsed']>x['elapsed'] and y['at']>=x['at'] for x,y in zip(events,events[1:]))
    assert start['source']==CLOSURE and start['engine']==ENGINE and start['input']==PIN
    assert start['sequence']==('0' if trial else '1') and start['bytes']==20836243072
    assert start['expected']==final['checkpoint']==WEIGHTS
    assert start['libraries'] and all(re.fullmatch('[0-9a-f]{64}',v) for v in start['libraries'].values())
    assert ready['options']==OPTIONS and ready['stage']>0 and done['count']==len(seq)
    assert abs(start['at']-monitor[0]['at'])<10000 and abs(final['at']-monitor[-1]['at'])<15000
    assert all(0<y['at']-x['at']<15000 for x,y in zip(monitor,monitor[1:]))
    assert min(v['min'] for v in monitor)>32*2**30 and max(v['peak'] for v in monitor)>0
    decisions=events[3:-3]
    snapshots=[ready]+decisions
    assert all(v['local']['vram']+v['local']['gtt']>12*2**30 and v['free']>32*2**30 for v in snapshots)
    assert ready['local']['engines']>0 and decisions[-1]['local']['engines']>ready['local']['engines']
    prediction_by_arm={arm:{} for arm in ('plain','examples')}
    for n,((i,kind),v) in enumerate(zip(seq,decisions,strict=True)):
        prompt,prev=request(src,i,kind)
        assert (v['n'],v['i'],v['arm'])==(n,i,kind)
        assert v['digest']==stamp(prompt.encode()) and v['examples']==prev
        assert not prev if kind=='plain' else len(prev)==min(16,i//20)
        assert all(s<min(320,i) and src['items'][s][0]==src['items'][i][0] for s in prev)
        assert 0<v['remote']<=v['wall'] and v['votes']==prediction(v['answer'])
        assert v['local']['engines']>=v['dispatch_before']
        assert v['generated']>0 and 0<v['tokens']<=8192
        key=order0[i][2]
        assert key not in prediction_by_arm[kind]
        prediction_by_arm[kind][key]=v['votes']
    f=lambda k:max(v[k] for v in snapshots)
    metrics=dict(
        duration_ns=final['elapsed'],check_before_ns=first['elapsed']-start['elapsed'],
        setup_ns=ready['elapsed']-first['elapsed'], serving_ns=done['elapsed']-ready['elapsed'],
        shutdown_ns=closed['elapsed']-done['elapsed'],check_after_ns=final['elapsed']-closed['elapsed'],
        exit_code=closed['status'],gpu_ns=decisions[-1]['local']['engines']-ready['local']['engines'],
        server_peak_rss=max(v['child']['VmHWM'] for v in snapshots),
        system_gtt_peak=f('gtt'),free_low=min(x['min'] for x in monitor),
        device_peak=max(v['local']['gtt']+v['local']['vram'] for v in snapshots),
        arms={name:arm_stats([v for v in decisions if v['arm']==name]) for name in prediction_by_arm})
    return metrics,prediction_by_arm


def grade(answers,truth):
    # Only scored cases were served. Padding covers the unrelated 320 keys required by the scorer.
    assert stamp(truth.read_bytes())==TRUTH
    target=read(truth)
    padded={}
    invalid={}
    for name,press in answers.items():
        assert set(press)==set(target)
        invalid[name]=[key for key,x in press.items() if x is None]
        padded[name]={k:(press.get(k) or '00') for _,j,k in order()}
    report=score(target,padded)
    for arm,keys in invalid.items():
        marks=report['arms'][arm]
        for key in keys:
            # Remove even incidental credit for a missing reply.
            hits=int(target[key]=='00')
            marks['first']-=int(target[key][0]=='0')
            marks['second']-=int(target[key][1]=='0')
            marks['joint']-=hits
            marks['jobs'][key[:3]]['joint']-=hits
            marks['items'][key]=0
        marks['malformed']=keys
        assert marks['joint']==sum(v==target[k] for k,v in answers[arm].items())
    return report


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('folder',type=Path)
    parser.add_argument('inputs',type=Path)
    parser.add_argument('--practice',action='store_true')
    parser.add_argument('--key',type=Path)
    parser.add_argument('--save',type=Path)
    args=parser.parse_args()
    result,replies=verify(args.folder,args.inputs,args.practice)
    out=dict(cost=result,replies=replies)
    if not args.practice:
        if args.key:
            out['scores']=grade(replies,args.key)
        else:
            from rebuild_open import rebuild
            with TemporaryDirectory() as temp:
                d=Path(temp)/'check'
                with redirect_stdout(StringIO()):rebuild(d)
                out['scores']=grade(replies,d/'truth.json')
        print({k:(v['joint'],v['first'],v['second']) for k,v in out['scores']['arms'].items()})
    if args.save:
        with args.save.open('xb') as stream:stream.write(compact(out))
    for arm,r in result['arms'].items():
        print(arm,r['n'],'malformed',r['malformed'],'median seconds',r['wall']['median']/1e9)
    print('elapsed',result['duration_ns']/1e9,'s','device bytes',result['device_peak'],'sha256',stamp(compact(out)))


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions')
    main()
