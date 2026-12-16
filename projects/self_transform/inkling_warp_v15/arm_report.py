"""Read aggregate and per-request evidence for Arm V and its repeat."""
from itertools import product
import json
from paths_report import parse, heading, RAW, REFERENCE

ARMS='v111 v100 v010 v001 v110 v011 v000 v101 rep010 e100 e010 e001 e110 e011 e101'.split()


def need(ok,why):
    if not ok:
        raise ValueError(why)


def report():
    heading('When the same saved edit acts')
    events,get,results=parse('visits01',ARMS)
    plan=get('plan')
    prior=[q for q in map(json.loads,(RAW/'mediate01.jsonl').read_text().splitlines())
           if q.get('arm')=='natural']
    need(plan['arms']==ARMS and events[-1]['peak_kib']<52*2**20 and events[-1]['seconds']<4500,'plan')
    for event in ['decode','active']:
        q,=[x for x in prior if x['event']==event]
        need(plan['reference'][event]==get(event,'v111')['sha']==q['sha'],'natural')
        need(get(event,'v010')['sha']==get(event,'rep010')['sha'],'repeat')
    need(plan['packet']==get_source(),'packet')
    by={}
    for arm in ARMS:
        cnt=get('count',arm)
        n=36*(1+arm[-3:].count('1'))
        need(cnt['calls']>2 and cnt['corrected']==n*cnt['calls'] and cnt['taps']==0,'visits')
        batches=[x for x in events if x['event']=='batch' and x['arm']==arm]
        d=get('decode',arm)
        need([b['n'] for b in batches]==[8,8] and sum(b['emitted'] for b in batches)==d['tokens'],'batches')
        items=json.loads((RAW/f'visits01_{arm}.score.json').read_bytes())['items']
        need(sum(v['tokens'] for v in items.values())==d['tokens'],'tokens')
        by[arm]={j for j,x in items.items() if x['pass_native']}
    print('\nThe three digits denote the middle visits in order. All arms correct the outer layers. '
          'The v rows use the saved strength. The e rows match the summed squared weight change across calls. '
          'rep010 repeats v010. Each token still crosses 48 blocks.\n')
    print('| Arm | Lost functions relative to v111 | Gained | Lost facts |')
    print('|---|---|---|---|')
    fmt=lambda names:', '.join(sorted(names)) or 'none'
    for a in ARMS:
        print(f"| {a} | {fmt(by['v111']-by[a])} | {fmt(by[a]-by['v111'])} | {fmt(get('active',a)['lost'])} |")
    print('\n| Enable visit | Other visits off or on | Newly correct | Newly wrong |')
    print('|---|---|---:|---:|')
    for j in range(3):
        for other in product('01',repeat=2):
            s=''.join(other)
            key=lambda b:'v'+s[:j]+b+s[j:]
            x,y=by[key('0')],by[key('1')]
            print(f'| {j+1} | {key("0")[1:]} to {key("1")[1:]} | {len(y-x)} | {len(x-y)} |')
    print(f"\nAll output and logit repeat checks passed. Wall {events[-1]['seconds']:.2f} seconds. "
          f"Peak RSS {events[-1]['peak_kib']:,} KiB.")


def get_source():
    from recount import ST14,digest
    return digest(ST14/'task_packets/rank1.bin')


if __name__=='__main__':
    report()
