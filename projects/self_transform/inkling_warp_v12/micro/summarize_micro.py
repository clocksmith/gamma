"""Reconcile all events, action timings and free outputs. Use only published records."""
from __future__ import annotations
import json
from pathlib import Path
from judge_micro import ADAPTER,SMALL,FULL,DROP,TRAIN,read,need,SITE
ROOT=Path('micro-run')


def identity(k):
    return read(ROOT/(k+'.json'))


def main():
    audit=read('micro-judgment.json')
    arms=audit['arms']
    order=('base',*TRAIN,*DROP)
    ref=read('../generation/audit.json')['counts']
    events=[json.loads(l) for l in Path('micro-log.jsonl').read_text().splitlines()]
    need(events[0]['event']=='loaded' and events[1]['event']=='open' and events[-1]['event']=='close','events')
    lo=next(i for i,v in enumerate(events) if v['event']=='fitted')
    need(not any(v['event']=='generated' for v in events[:lo]),'early access')
    need(not any(v['event'] in ('fit','update') for v in events[lo:]),'late tuning')
    done=[k for k in order if not arms[k].get('failed')]
    evals=[v for v in events if v['event']=='generated']
    need([(v['arm'],v['s'],v['site']) for v in evals]==[(k,identity(k)['elapsed_s'],SITE) for k in done],'score order')
    for tag in TRAIN:
        if tag not in done:continue
        fit=read(ROOT/(tag+'-fit.json'))
        seen=[v for v in events if v.get('arm')==tag and v['event']=='update']
        need(len(seen)==24 and all(all(v[k]==val for k,val in row.items()) for row,v in zip(fit['steps'],seen,strict=True)),
             'training trace')
        report=[v for v in events if v.get('arm')==tag and v['event']=='fit']
        need(len(report)==1 and report[0]['loss']==arms[tag]['loss'] and report[0]['s']==fit['total_s'],'fit result')
    print('# Thirteen independent fits at 492 bytes')
    print('\nEight known requests. Correct requires termination, parsing and agreement on 324 integer inputs for each function. Recovered includes answers after translation. A lost fact was correct before installation. Same output counts identical sequences, including the final token, compared with the 492-byte combined program.')
    print('\n| Method | Ended | Parse | Correct | Recovered | Lost facts | Same output | Misses |')
    print('|---|---:|---:|---:|---:|---:|---:|---|')
    cases=set(read('../generation/functions.json')['dev']['base'])
    target=read(ROOT/'combined-scored.json') if 'combined' in done else None
    for tag in order:
        q=arms[tag]
        if tag not in done:
            print(f'| {tag} | rejected | | | | | | |')
            continue
        records=read(ROOT/(tag+'-scored.json'))
        same=sum(v['sha']==target[k]['sha'] for k,v in records.items()) if target else '—'
        print('|',tag,'|',q['end'],'|',q['grammar'],'|',q['n'],'|',len(q['recovered']),'|',len(q['lost']),'|',same,
              '|',', '.join(sorted(cases-set(q['correct']))) or '—','|')
    print('\n## Fitting and serving\n\nEach fit is charged the full cost of the shared initial gradient. Fit hits count next-token matches at 280 teacher-forced positions. Input is summed token count across the eight requests. Nodes counts distinct causal prefixes. Cache is the allocated history in bytes. Total is the wall clock for this evaluation arm including checks, excluding training.')
    print('\n| Method | Hits | Fit loss | Fit s | Input | Nodes | Prefill s | Output | Decode s | Cache B | Total s |')
    print('|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|')
    for k in done:
        s=arms[k]
        record=identity(k)
        t=record['work']
        need(record['elapsed_s']>=t['seconds']>=0 and abs(t['seconds']-t['prefill_s']-t['decode_s'])<1e-4,'time')
        fit=f"{s['fit']} | {s['loss']:.6f} | {s['training_s']:.2f}" if k in TRAIN else '— | — | —'
        print(f"| {k} | {fit} | {t['prefix']} | {t['nodes']} | {t['prefill_s']:.2f} | {s['emitted']} | {t['decode_s']:.2f} | {s['cache']:,} | {record['elapsed_s']:.2f} |")
    print('\n## State changes\n\nInstall and removal are elapsed CPU milliseconds observed once per arm. In-place timing includes two scans and the two projection digests. Attaching a branch does not need those checks. The expanded bytes column counts the instruction arrays or resident FP32 factors, excluding payload, decoder, Python allocations and the shared sine table.')
    print('\n| Arm | Changed words | Expanded bytes | Install ms | Remove ms |')
    print('|---|---:|---:|---:|---:|')
    for k in done[1:]:
        s=arms[k]
        words='—'
        if k not in ADAPTER:
            a=identity(k)['action']
            need(a['install']['counts']==a['undo']['counts'] and a['undo']['states']==SITE,'inverse')
            for motion,charge in [('install','attach_s'),('undo','detach_s')]:
                u=a[motion]
                need(sum(u[f+'_ns'] for f in ('decode','hash_in','pre','write','hash_out'))<=u['total_ns']<=a[charge]*1e9+1,'clock')
            words=f"{s['words']:,}"
        print(f"| {k} | {words} | {s.get('workspace',s['active']):,} | {s['install_s']*1000:.3f} | {s['undo_s']*1000:.3f} |")
    print('\n## Earlier reference session\n\nThese used the same development requests in a separate process. The public teacher had additional training and the translator is a later control. The clocks come from that process. No paired latency comparison follows.')
    print('\n| Method | Native | Recovered | Lost facts | Input | Output | Generation s |')
    print('|---|---:|---:|---:|---:|---:|---:|')
    for k in ('base','syntax','shots','teacher','rank4','q2','sibling','real','shift'):
        v=ref[k]
        print(f"| {k} | {len(v['correct'])} | {len(v['recovered'])} | {len(v['lost'])} | {v['prefix']} | {v['emitted']} | {v['seconds']:.2f} |")
    print(f"\nThis compact session used {audit['elapsed']:.2f} seconds including shared setup. Peak process RSS was {audit['max_kib']:,} KiB.")
    print(f"\nCombined superiority gate **{'passed' if audit['passes'] else 'failed'}**. Specific attribution to both terms **{'passed' if audit['both'] else 'failed'}**.")


if __name__=='__main__':main()
