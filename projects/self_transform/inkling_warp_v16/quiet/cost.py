"""Recompute both original and both revised sessions including every rejection."""
from pathlib import Path
from tempfile import TemporaryDirectory
from statistics import median
import json,sys
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path.insert(0,str(ROOT))
from records import extract
from check_views import check,owner


def row(xs):
    assert xs
    return [len(xs),*[median(r[k] for r in xs) for k in [3,4]]]


def cost(baseline,run):
    steps=run['by_step']
    steady=[r for r in steps if not r[5]]
    changes=[r for r in steps if r[5]]
    assert len(steady)==run['kept']
    valids=[r for r in steady if r[2]]
    assert valids and changes
    assert len(steady)+len(changes)==run['commands']
    assert all(r[2] for r in changes)
    orig,after=[d['histories']['chat'] for d in [baseline,run]]
    for field in ['tokens','thread','response','approved','lesson_bytes','original_recall','final_recall','commands','rejected','schedule']:
        assert baseline[field]==run[field]
    assert orig['once']-after['once']==len(steady)
    assert orig['write']>after['write'] and orig['read']==after['read']
    items={tag:row(q) for tag,q in [('accepted_reused',valids),('rejected',[r for r in steady if not r[2]]),
         ('refreshed',changes)] if q}
    for k in sorted({r[1] for r in steps if r[2]}):
        items['command_'+k]=row([r for r in steps if r[2] and r[1]==k])
    return dict(median_ms=items,chat_restores=[orig['once'],after['once']],bytes=[orig['write'],after['write']],
        saved_bytes=orig['write']-after['write'],duration=[baseline['total_ms'],run['total_ms']],
        boot=[baseline['init_ms'],run['init_ms']],peak=[baseline['peak_device'],run['peak_device']])


def verify(scratch):
    out={}
    for label in ['confirmed','reloaded']:
        previous=ROOT/'owner/confirmed.json' if label=='reloaded' else None
        owner.HERE=ROOT/'owner'
        original=scratch/label
        extract(owner.HERE/(label+'.zip'),original)
        control=owner.review(original,owner.HERE/(label+'.json'),previous)
        assert owner.packed(control)==(original/'audit.json').read_bytes()
        for mode in (['quick'] if previous else ['guard','quick']):
            name=mode+'-'+label
            copy=scratch/name
            extract(HERE/(name+'.zip'),copy)
            earlier=HERE/'quick-confirmed.json' if previous else None
            trial=check(copy,HERE/(name+'.json'),mode,earlier)
            assert owner.packed(trial)==(copy/'audit.json').read_bytes()
            out[name]=cost(control,trial)
    return out


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions')
    with TemporaryDirectory()as scratch:
        print(json.dumps(verify(Path(scratch)),indent=2,sort_keys=True))
