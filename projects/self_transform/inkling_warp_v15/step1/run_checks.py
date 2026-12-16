"""Rebuild evidence and compare the two device runs. No model loading."""
from pathlib import Path
import csv
import io
import json
import sys

from score import (BASE, ALL, ARMS, BRANCHES, DESKS, DEFAULTS, GIB, TICKETS, combine, read_run,
                   retrieval, summarize, truth, verify_inputs)


def collect(paths,pack,idx,backend):
    record=combine(paths,pack,idx,backend)
    summary=summarize(record)
    calls,starts,recall,direct,repair,roots=record
    raw=[e for folder in paths for e in read_run(folder/'events.jsonl')]
    watch=[r for folder in paths for r in read_run(folder/'monitor.jsonl')]
    for e in roots.values():
        assert e['kv']==(40*1024+8*3000)*4096
    for e in starts.values():
        assert e['kv']==(40*1024+8*e['n'])*4096
    for k,value in calls.items():
        # Global layers see the complete history. Even the nearest recorded
        # default has left every local window in the long arm.
        dist=3000-2731+value['added']+value['question']+value['output']
        assert (dist<1024)==(k[-1]=='short')
    summary['device']={
        'vendor':backend,'arch':raw[0]['arch'],'description':raw[0]['description'],
        'launches':len(paths),
        'load_s':round(sum(x['elapsed'] for x in raw if x['event']=='pipeline')/1e3,2),
        'total_s':round(sum(x['elapsed'] for x in raw if x['event']=='complete')/1e3,2),
        'peak_device_bytes':max(x.get('peak',0) for x in raw),
        'peak_observed_rss_bytes':max(x.get('rss',0) for x in raw),
        'low_observed_ram_gib':round(min(x['min'] for x in watch)/GIB,2),
        'peak_three_images':max(roots[h]['bytes']+sum(starts[h,d,a]['bytes'] for a in ARMS)
                                 for h,d in BRANCHES),
        'before_and_after_reassembly':sum(x['event']=='audit' for x in raw),
        'direct_repeats':len(direct),'replayed_turns':len(repair),
        'decisions_with_observed_drm_movement':sum(x['before']!=x['after'] for x in raw if x['event']=='decision')
                                               if backend=='amd' else None}
    for arm in ARMS:
        s=summary[arm]
        s.pop('query_peer_motion')
        s['unrestricted_action_in_grammar']=sum(calls[*k,arm]['fields'][0]['unrestricted'] in
              [pack['grammar']['tokens'][v] for v in ('ask','stop','run')] for k in ALL)
        s['recall_raw_correct']=[sum(recall[h,d,arm][j]['unrestricted']==
            pack['grammar']['tokens'][DEFAULTS[h][j]] for h,d in BRANCHES) for j in (0,1)]
        # Preserve a wrong reply as failure even when it arrives quickly.
        s['cold_complete_correct']=sum(tuple(direct[h,d,arm]['outcome'])==truth(h,d,direct[h,d,arm]['i'])
                                      for h,d in BRANCHES)
    return record, summary


def joined(records):
    text=io.StringIO()
    writer=csv.writer(text,lineterminator='\n')
    writer.writerow(['history','suite','runner','policy','ticket','request','expected',
                     *[dev+'_'+a+v for dev in records for a in ARMS
                       for v in ['_reply','_ms','_policy_tokens','_selected']]])
    for h,d,i in ALL:
        out=[h,*DEFAULTS[h],DESKS[d],i,TICKETS[i],' '.join(truth(h,d,i))]
        for r in records.values():
            for a in ARMS:
                e=r[0][h,d,i,a]
                out.extend([' '.join(e['outcome']),round(e['wall'],2),e['added'],' '.join(map(str,e['selected']))])
        writer.writerow(out)
    return text.getvalue()


def cross(records):
    a,b=records.values()
    out={}
    for arm in ARMS:
        disagreements=[]
        for k in ALL:
            x,y=a[0][*k,arm],b[0][*k,arm]
            assert x['selected']==y['selected'] and x['added']==y['added']
            if x['outcome']!=y['outcome']:disagreements.append(k)
        out[arm]={'same_answer':128-len(disagreements),'differing_cases':disagreements}
    return out


def generate(folder):
    pack=verify_inputs(folder/'inputs.json')
    idx=retrieval(pack)
    records={}
    results={}
    for backend in ('amd','nvidia'):
        paths=sorted((folder/backend).glob('run*'))
        records[backend],results[backend]=collect(paths,pack,idx,backend)
    results['agreement']=cross(records)
    return {'scores.json':json.dumps(results,sort_keys=True,indent=2)+'\n','calls.csv':joined(records)}


if __name__=='__main__':
    if not __debug__:
        sys.exit('Run with assertion checks enabled.')
    args=sys.argv[1:]
    if args in (['amd'],['nvidia']):
        folder=BASE/'receipts'
        pack=verify_inputs(folder/'inputs.json')
        sessions=sorted((folder/args[0]).glob('run*'))
        _,summary=collect(sessions,pack,retrieval(pack),args[0])
        print(json.dumps(summary,indent=2,sort_keys=True))
        sys.exit(0)
    if args not in ([],['write']):
        sys.exit('Use run_checks.py [amd|nvidia|write]')
    out=generate(BASE/'receipts')
    for name,text in out.items():
        if sys.argv[1:]==['write']:
            with (BASE/name).open('x') as f:
                f.write(text)
        else:
            assert sys.argv[1:]==[] and (BASE/name).read_bytes()==text.encode()
        print(name,'ok')
