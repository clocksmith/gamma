"""Reconcile the tables against the receipt. The main scoring path uses no training code."""
from audit_functions import *
from pair_trace import trace,packet

HERE=Path('functions-run')
LABELS={'base':'Base','syntax':'Syntax prompt','shots':'Four examples','teacher':'Full public LoRA',
        'rank4':'Rank four','q2':'Two-bit rank one','fwht':'Seeded rank one','shift':'Translation',
        'real':'Three real shears','sibling':'Sibling turn and waves','cross':'Cross-group turn and waves',
        'no-spin':'Sibling without turn','no-wave':'Sibling without waves','no-both':'Sibling without either'}


def public():
    fixed=read('functions.json')
    root=Path('../languages')
    gold=read('../../inkling_warp_v11/signed/retain.json')
    report=read('audit.json')
    q=report['counts']
    events=[json.loads(b) for b in Path('functions-log.jsonl').read_text().splitlines()]
    need(events.pop(0)['event']=='loaded','load event')
    need(events[0]['event']=='open' and events[-1]['event']=='close','event envelope')
    need(events[0]['sha']==events[-1]['whole']==report['opening'],'base return')
    need([e['arm'] for e in events if e['event']=='generated']==list(LABELS),'arm order')
    know=read(HERE/'opening.json')
    last=read(HERE/'closing.json')
    need(know['facts']['raw_sha']==last['facts']['raw_sha'],'raw factual logit digest')
    need(know['threads']==6 and report['session']==last['elapsed_s'],'hardware')
    checks={r['label'].split('.')[0]:r for r in read('geometry.json')}
    need(set(checks)==set(LABELS)-{'base','syntax','shots','teacher',*MAGIC},'geometry inclusion')
    for i in ARMS:
        steps=[{k:v for k,v in e.items() if k not in ('event','rss','when','arm')} for e in events
               if e.get('arm')==i and e['event']=='update']
        need(steps==read(HERE/(i+'-fit.json'))['steps'],'gradient accounting')
    for k in LABELS:
        entry=q[k]
        record=read(HERE/(k+'.json'))
        z=read(HERE/(k+'-scored.json'))
        need(facts(record,gold).count(True)==entry['facts'],'fact count')
        need(record['work']['cap']==96 and record['work']['seconds']>=0,'generation')
        need(abs(record['work']['seconds']-record['work']['prefill_s']-record['work']['decode_s'])<.0001,'clock')
        req=fixed['dev'].get(k,fixed['dev']['base'])
        results=goals(k,record,z,req)
        need(all(entry[x]==v for x,v in results.items()),'functions')
        need(entry['correct']==sorted(j for j in z if z[j]['success']),'credit')
        if k in checks:
            a=checks[k]
            need(entry['applied']==a['states'] and
                 a['packet']==hashlib.sha256((HERE/(k+'.bin')).read_bytes()).hexdigest(),'offline equality')
            for site,ctrl in a['weights'].items():
                need(ctrl['moves']==record['action']['install']['counts'][site][3],'moves')
                need(0<=ctrl['parity']<=ctrl['rank_lo']<=ctrl['rank_hi']==2048,'minor')
                if k in ('sibling','cross'):need(ctrl['parity']==2048,'rank')
            if k in DROP:
                src=(HERE/'sibling.bin').read_bytes()
                sample=bytearray(src[:-32])
                disabled={'no-spin':(0,),'no-wave':(1,2),'no-both':(0,1,2)}[k]
                for j in range(3):
                    s=16+j*1348
                    sample[s+2]={'no-spin':2,'no-wave':1,'no-both':0}[k]
                    for v in range(192):
                        for r in disabled:sample[s+4+384+5*v+r]=0
                need(bytes(sample)==(HERE/(k+'.bin')).read_bytes()[:-32],'ablation')
    need(packet()==(-64,-128,14,1,-2700,-2880),'trace')
    print('# The eight new functions\n')
    print('Each request requires an entire function in the restricted Hemlock grammar, termination within 96 tokens and 324 correct values. '
          'A missing parse scores zero. Translation is a separate diagnostic on these same outputs. '
          'The 16 factual questions are reused development probes. The new losses column counts previously correct answers that changed to errors.')
    print('\n| Method | Terminated | Parsed | Correct | After translation | Facts /16 | New losses | Native misses |')
    print('|:--|--:|--:|--:|--:|--:|--:|:--|')
    all_ids=set(fixed['dev']['base'])
    for tag,name in LABELS.items():
        x=q[tag]
        print('| '+' | '.join(map(str,[name,x['end'],x['grammar'],len(x['correct']),len(x['recovered']),x['facts'],
                                  len(x['lost']),', '.join(sorted(all_ids-set(x['correct']))) or '—']))+' |')
    print('\n## Fitting and serving\n')
    print('Times are seconds for one development batch of eight requests, in fixed order. The input columns show original prompt length summed across lanes and the number of distinct prefix nodes computed. Cache is allocated model history in bytes. '
          'The arm total includes setup, replay checks and teardown. The three prompt arms reuse the original factual checks. '
          'Shared gradient preparation is charged to each fit. In the training columns every token saw its correct predecessors.')
    print('\n| Arm | Fit hits /280 | Fit NLL | Fit s | Input tokens | Nodes | Prefill s | Output tokens | Decode s | Cache B | Arm s |')
    print('|:--|--:|--:|--:|--:|--:|--:|--:|--:|--:|--:|')
    for k,name in LABELS.items():
        x=q[k]
        w=read(HERE/(k+'.json'))['work']
        fit=x.get('fit')
        fields=[fit['hits'],format(fit['loss'],'.7f'),format(fit['total_s']+report['initial']['seconds'],'.2f')] if fit else ['—']*3
        fields.extend([x['prefix'],x['nodes'],format(w['prefill_s'],'.2f'),x['emitted'],format(w['decode_s'],'.2f'),
                       x['cache'],format(x['setup'],'.2f')])
        print('| '+name+' | '+' | '.join(map(str,fields))+' |')
    print('\n## Placement and removal\n')
    print('Serving only. Wall times include the two flat hashes for each in-place change. Unmerged LoRAs are decoded into FP32. Releasing the hook list is different work from undoing a weight program. '
          'The columns for row and pair data exclude the shared sine table, instructions, Python and runtime allocations. See also the [optimized CPU path](../gqa_cpu/PLAN.md).')
    print('\n| Method | File B | Active factor B | Expanded instruction B | Attach or apply ms | Remove ms | Changed words | Parity ranks 11 / 17 / 23 |')
    print('|:--|--:|--:|--:|--:|--:|--:|:--|')
    for k in ARMS+DROP:
        v=read(HERE/(k+'.json'))['action']
        if k in checks:
            measurement=checks[k]['weights']
            rank=' / '.join(str(y['parity']) for y in measurement.values())
            count=sum(y['moves'] for y in measurement.values())
            scratch=v['install']['packed_workspace']
        else:rank,count,scratch='—',0,0
        print('| '+' | '.join(map(str,[LABELS[k],v['packed'],v['live'],scratch,format(v['start_s']*1000,'.3f'),
                                format(v['return_s']*1000,'.3f'),count,rank]))+' |')
    meta=read(HERE/'teacher.json')['cold']['info']
    print(f"\nThe full adapter occupied {meta['size']:,} bytes on disk and {meta['payload_bytes']:,} active factor bytes. "
          f"It loaded in {meta['load_s']:.2f} s. The entire session lasted {report['session']:.2f} s, including a {know['load']:.2f} s checkpoint load. "
          f"Peak process RSS was {report['peak']/2**20:.3f} GiB. The CPU model had six threads.")
    print('\nParity rank is a lower bound on ordinary rank. An even displacement can have parity rank zero with substantial movement. '
          'The upper bound is 2,048 touched columns, so equality certifies the rank for the two combined programs. '
          'The methods have different realized distances. Exact causal attribution of a nonlinear advantage would also need a movement-matched comparison.')
    print('\nThe development advantage criterion '+('passed' if report['advantage'] else 'failed')+'. All tests are in [audit.json](audit.json).')


if __name__=='__main__':public()
