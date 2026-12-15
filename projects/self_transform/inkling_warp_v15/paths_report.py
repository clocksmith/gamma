"""Behavior under expert intervention and shortened recurrent schedules."""
from hashlib import sha256
from pathlib import Path
import json
import sys
from recount import base, logits, RAW, read, require, score


REFERENCE=read(RAW/'masks01_qkv.score.json')
ORIGINAL={k for k,x in REFERENCE['items'].items() if x['pass_native']}


def parse(name,arms):
    events=[json.loads(x) for x in (RAW/(name+'.jsonl')).read_text().splitlines()]
    require(events[-1]['event']=='complete' and events[-1]['count']==len(arms),'run')
    def get(kind,arm=None):
        v,=[q for q in events if q['event']==kind and (arm is None or q.get('arm')==arm)]
        return v
    require(get('runtime')['threads']==6 and get('open')['model']==base and get('open')['logits']==logits,'model')
    results={}
    for arm in arms:
        q=score(name,get,arm,REFERENCE)
        successes={k for k,v in q['items'].items() if v['pass_native']}
        require(get('active',arm)['kept']==15-len(get('active',arm)['lost']),'retention')
        results[arm]=(len(successes),ORIGINAL<=successes and get('active',arm)['kept']==15)
    return events,get,results


def heading(title):
    print(f'# {title}\n')
    print('Gains, losses and changed texts compare each arm against the installed Q/K/V specialist. '
          'Native function passes are primary. Alternate includes a separate translator.\n')
    print('| Arm | Native /16 | Alternate /16 | Facts /15 | Gained | Lost | Texts changed |')
    print('|---|---:|---:|---:|---:|---:|---:|')


def mediation():
    arms=['natural','ids','both']
    heading('Isolating the role of expert selection')
    e,get,r=parse('mediate01',arms)
    expected=[x['first_logits'] for x in map(json.loads,(RAW/'cpu01.jsonl').read_text().splitlines())
              if x['event']=='batch' and x.get('arm')=='base']
    print('\nThe following comparisons use the same token prefix within each pair. '
          'Each development arm is free to generate a different continuation. '
          'For forced arms the differences reflect what the edited path would have selected before each clamp, conditional on earlier interventions.\n')
    print('| Arm | Visits × positions | Order differs | Membership differs | Replaced /8 (%) | Paired cache bytes | Seconds |')
    print('|---|---:|---:|---:|---:|---:|---:|')
    for arm in arms:
        pairs=[x for x in e if x['event']=='paired' and x['arm']==arm]
        require([x['first'][0] for x in pairs]==expected and len(expected)==2,'prefix')
        if arm=='natural':
            require([x['first'][1] for x in pairs]==get('reference')['hashes'],'observation')
        require(sum(x['emitted'] for x in pairs)==sum(q['tokens'] for q in
                read(RAW/f'mediate01_{arm}.score.json')['items'].values()),'lengths')
        for x in pairs:
            require(len(x['counts'])==48 and len(x['cache'])==2 and x['cache'][0]==x['cache'][1],'coverage')
            for j,(n,a,m,b) in enumerate(x['counts']):
                require(n==x['nodes']+x['emitted']-8 and 0<=m<=a<=n and m<=b<=8*m,'counts')
        n,a,m,b=[sum(v[i] for p in pairs for v in p['counts']) for i in range(4)]
        peak=max(sum(p['cache']) for p in pairs)
        cost=sum(p['seconds'] for p in pairs)
        print(f'| {arm} | {n:,} | {a:,} | {m:,} | {100*b/(8*n):.3f} | {peak:,} | {cost:.2f} |')
    print('\nThe natural behavior check '+('passed.' if r['natural'][1] else 'failed.'))
    print('\n## Secondary breakdown of the natural arm by depth\n')
    print('| Visits | Changed sets | Total | Sets changed | Individual slots replaced |')
    print('|---|---:|---:|---:|---:|')
    runs=[p['counts'] for p in e if p['event']=='paired' and p['arm']=='natural']
    for lo,hi in [(0,6),(6,18),(18,30),(30,42),(42,48),(0,48)]:
        n,_,m,b=map(sum,zip(*(row for batch in runs for row in batch[lo:hi])))
        print(f'| {lo+1}–{hi} | {m:,} | {n:,} | {100*m/n:.2f}% | {100*b/(8*n):.2f}% |')
    print('\n## Forced arms compared with natural generation\n')
    print('| Arm | Changed texts | Newly correct | Newly wrong | Lost factual probes |')
    print('|---|---|---|---|---|')
    items=[read(RAW/f'mediate01_{a}.score.json')['items'] for a in arms]
    def flag(a,k):
        return a[k]['pass_native']
    natural=items[0]
    for a,cur in zip(arms[1:],items[1:],strict=True):
        fmt=lambda xs:', '.join(sorted(xs)) or 'none'
        diff=[k for k in cur if cur[k]['sha_text']!=natural[k]['sha_text']]
        gain=[k for k in cur if flag(cur,k) and not flag(natural,k)]
        lost=[k for k in cur if flag(natural,k) and not flag(cur,k)]
        misses=get('active',a)['lost']
        print(f'| {a} | {fmt(diff)} | {fmt(gain)} | {fmt(lost)} | {fmt(misses)} |')


def short(names):
    heading('Shorter schedules on Hemlock development')
    runs=[]
    results={}
    for label in names:
        arms=['once','twice'] if label.startswith('exit') else ['scalar','linear','groups','angle']
        e,get,r=parse(label,arms)
        require(e[-1]['peak_kib']<52*1024**2,'memory')
        results.update(r)
        for a in arms:
            packet=(RAW/f'{label}_{a}.rp').read_bytes()
            q=get('schedule',a)
            require(sha256(packet).hexdigest()==q['sha'] and sha256(packet[:-32]).digest()==packet[-32:]
                    and len(packet)==q['bytes']<=440,'packet')
            runs.append((a,q,get('decode',a)))
    print('\n| Arm | Visits | Combined bytes | Emitted | Cache bytes | Prefill s | Decode s |')
    print('|---|---:|---:|---:|---:|---:|---:|')
    for a,q,d in runs:
        print(f"| {a} | {q['visits']} | {15944+q['bytes']:,} | {d['tokens']} | {d['cache']:,} | {d['prefill']:.2f} | {d['decode']:.2f} |")
    print('\nA plain exit preserves all the original successes and factual controls — '+
          ('yes.' if any(results[k][1] for k in ['once','twice']) else 'no.'))
    if 'angle' in results:
        best=max(q[0] for k,q in results.items() if k!='angle')
        print('\nTwo more native successes than each control while preserving all required behavior — '+
              ('yes.' if results['angle'][1] and results['angle'][0]>=best+2 else 'no.'))


if __name__=='__main__':
    if len(sys.argv)==1:
        mediation()
    else:
        short(sys.argv[1:])
