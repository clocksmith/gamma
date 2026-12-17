"""Reconcile wall times and logical storage on the open development run."""
from statistics import median
import json
import sys
from verify import HERE,verify,times,read_run,MODES,KINDS


def ledger():
    f=HERE/'receipts/amd'
    pack=json.loads((HERE/'receipts/inputs.json').read_bytes())
    calls,summary=verify(f,pack)
    results=json.loads((HERE/'scores.json').read_bytes())['results']
    entries=read_run(f/'events.jsonl')
    def events(kind):return [x for x in entries if x['event']==kind]
    audits=events('audit')
    assert len(events('bound'))==len(events('unbound'))
    assert all(a['ids']==b['ids'] for a,b in zip(events('bound'),events('unbound'),strict=True))
    phases={}
    for arm in MODES:
        cost={}
        for kind in KINDS:
            req=[r for (m,k,j),r in calls.items() if (m,k)==(arm,kind)]
            assert len(req)==8 and req[0]['firstCall'] and not any(e['firstCall'] for e in req[1:])
            cost[kind]=dict(first_use_s=round(req[0]['settled']/1000,5),
                warm_s=times(r['settled'] for r in req[1:]),
                first_from_run_s=times(r['first'] for r in req),
                decode_after_first_s=times(r['decode'] for r in req),
                actual_tokens=sum(len(r['tokens']) for r in req),demo_per_request=[r['extra'] for r in req],
                role_tokens=req[0]['prefix'],activity=sum(r['before']!=r['after'] for r in req),
                extra_gpu=max(r['extraGpu'] for r in req),total_s=times(r['settled'] for r in req)['total'])
        assert abs(sum(row['total_s'] for row in cost.values())-results[arm]['total_s'])<.0002
        phases[arm]=cost
    original=summary['root']
    published=summary['public']
    public_ms={k:published[k] for k in ('restore','repair','save','verify')}
    cancel,=[x for x in events('settled') if x['context']['phase']=='cancel']
    done,=[x for x in events('clean') if x['tag']=='cancel']
    return dict(by_role=phases,
        worker_s=round(summary['elapsed']/1000,4),loads_s=round(events('loaded')[0]['elapsed']/1000,4),
        pipeline_ready_s=round(events('pipeline')[0]['elapsed']/1000,4),
        base_ms=[original['prefill'],original['save']],peak_tracked_device=summary['peak'],
        peak_sampled_host=max(x.get('rss',0) for x in entries),bank_bytes=audits[0]['bytes'],
        bank_verify_ms=[a['ms'] for a in audits],root_host_image=original['bytes']+original['meta'],
        max_logical_snapshot=original['bytes']+original['meta']+max(summary['largest_branch'],published['bytes']+published['meta']),
        binding_count=len(events('bound')),binding_median_ms=round(median(r['ms'] for r in events('bound')),5),
        cleanup_median_ms=round(median(r['ms'] for r in events('unbound')),5),
        cancelled_request_ms=cancel['wall'],after_cancel_checks_ms=done['at']-cancel['at'],
        public_ms=public_ms,branch_returns=len(events('return')),
        public_replay_elapsed_ms=sum(public_ms.values()),cached_probes=[summary['initial'],summary['committed']])


if __name__=='__main__':
    v=ledger()
    data=json.dumps(v,indent=2,sort_keys=True)+'\n'
    target=HERE/'costs.json'
    if sys.argv[1:]==['write']:target.write_text(data)
    else:assert target.read_text()==data
    print({k:t for k,t in v.items() if k!='by_role'})
    for a,row in v['by_role'].items():
        print(a, *(f"{r['first_use_s']:.2f} {r['warm_s']['median']:.2f}" for r in row.values()))
