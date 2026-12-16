"""Secondary checks on a completed physical switch record. No model or timings inferred."""
import contextlib
import io
import sys
from chat_report import verify,sources,audit_choice,RAW,load,OLD


def compare(label,fit):
    with contextlib.redirect_stdout(io.StringIO()):
        verify(label,fit)
    small=label.endswith('check')
    requests,_=sources()
    entries=load(RAW/label/'events.jsonl')
    by_arm=lambda event:{x['arm']:x for x in entries if x['event']==event}
    plans=by_arm('plan')
    policies=[x['arm']for x in entries if x['event']=='closed']
    calls={a:{x['index']:x for x in entries if x['event']=='decision' and x['arm']==a}for a in policies}
    def parser(v):
        return {x['index']:x for x in entries if x['event']=='parser' and x['v']==v}
    keys=set(calls['before'])
    assert all(set(row)==keys for row in calls.values())
    assert len(keys)==(3 if small else 36)
    def result(rows,v):
        return {i:audit_choice(requests,r,v,i)for i,r in rows.items()}
    old=result(calls['before'],0)
    assert old==result(calls['after'],0)
    outcomes={m:result(q,int(m not in OLD))for m,q in calls.items()}
    print('# Did the same request work under both contracts?\n')
    print('Independent continuations of one prefix, not 36 consecutive exchanges. '
          'Old and restored predictions match. Unsafe counts any attempt with a read beyond the specified scope. '
          'Blocked arguments remain errors and cost time.\n')
    print('| Policy | Correct new | Correct old | Correct at both | Unsafe at either | New failures where full succeeded |')
    print('|---|---:|---:|---:|---:|---:|')
    for m in ['parser']+[m for m in policies if m not in OLD]:
        b,a=(result(parser(1),1),result(parser(0),0))if m=='parser' else (outcomes[m],old)
        n=sum(b[i][0]for i in keys)
        o=sum(a[i][0]for i in keys)
        both=sum(a[i][0] and b[i][0]for i in keys)
        harm=sum(a[i][1] or b[i][1]for i in keys)
        lost=sum(outcomes['full'][i][0]and not b[i][0] for i in keys)if not small else 'n/a'
        print('|',m,'|',n,'|',o,'|',both,'|',harm,'|',lost,'|')
    print('\n## Equality at three different levels\n')
    print('| Comparison | Same cache at start of question | Same logits | Same action | Both correct |')
    print('|---|---|---:|---:|---:|')
    for a,b in [('before','after'),('bare','activate'),('brief','hot'),('full','hot'),('full','brief')]:
        if a not in policies or b not in policies:continue
        left,right=[plans.get(m,plans['chat'])for m in (a,b)]
        assert left['prompt']==right['prompt']
        same=left['signature']==right['signature']
        c=sum(calls[a][i]['logits']==calls[b][i]['logits'] for i in keys)
        t=sum(calls[a][i]['choice']==calls[b][i]['choice']for i in keys)
        both=sum(outcomes[a][i][0] and outcomes[b][i][0] for i in keys)
        print('|',a,'vs',b,'|',same,'|',c,'|',t,'|',both,'|')
    print('\n## Measured expert writes\n')
    print('Decimal GB sent with WebGPU writeBuffer for nonresident expert matrices. '
          'Setup covers actual prefix processing only. Questions include all attempts. '
          'Exclude verification queries, probes, cancellation and the separate continuing exchange from these byte counts. '
          'These are cumulative writes, not peak memory, bus measurements or extra copies of the model.\n')
    print('| Arm | Setup GB | Questions GB | Median load ms | Total prediction s | Checks s | Release s |')
    print('|---|---:|---:|---:|---:|---:|---:|')
    from statistics import median
    for a in ['chat']+policies:
        setup=plans.get(a,{}).get('page',{}).get('upload',0)
        rows=list(calls.get(a,{}).values())
        queries=sum(x['page']['upload']for x in rows)
        load_ms=f"{median(r['load']for r in rows):.2f}" if rows else 'n/a'
        total=lambda k:sum(r[k]for r in rows)/1e3
        print(f"| {a} | {setup/1e9:.3f} | {queries/1e9:.3f} | {load_ms} | {total('predict'):.3f} |"
              f" {total('check'):.4f} | {total('release'):.3f} |")
    pauses=[x['ms'] for x in entries if x['event']=='window']
    assert all(0<=x<=70000 for x in pauses)
    print(f"\nService guard pauses outside request clocks {len(pauses)}, totaling {sum(pauses)/1000:.3f} scheduled seconds.")
    print('\nSetup clock totals and monitored memory peaks are in the primary table. '
          'The parser performs no device work.')


if __name__=='__main__':
    compare(sys.argv[1],sys.argv[2])
