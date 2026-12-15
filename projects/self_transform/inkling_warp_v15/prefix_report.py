"""Recount all fresh comparisons. No model or data needed."""
import json
import math
from statistics import median
import sys

from recount import RAW, base, logits, require

ORDER='base A AB ABC BC B C AC left right both all next shift flat mirror'.split()
SUMS='raw indexed margin_indexed bytes checks margin_pairs'.split()


def verify(label):
    records=[json.loads(x) for x in (RAW/label/'events.jsonl').read_text().splitlines()]
    captures={}
    closes={}
    trials={}
    target={}
    final=records[-1]
    require(final['event']=='complete' and final['count']==256 and
            final['seconds']<4500 and final['peak_kib']<52*2**20,'completion or limits')
    def only(k):
        item,=[r for r in records if r['event']==k]
        return item
    test=only('fixtures')
    require(test['small']==[50421,67] and test['edge'] and test['controls'][0]==200,'rounding')
    require(only('open')['model']==base and only('open')['logits']==logits,'origin')
    require(only('runtime')['threads']==6 and not only('runtime')['cuda'],'device')
    restored=[r for r in records if r['event']=='restored']
    require([r['arm'] for r in restored]==['facts','other'] and all(
        r['sha']==logits and r['model']==base for r in restored),'restore')
    program=[json.loads(x) for x in (RAW/'bias01'/'events.jsonl').read_text().splitlines()]
    anchors={'base':next(r['bias'] for r in program if r['event']=='input')}
    for r in program:
        if r['event']=='active':
            anchors['all' if r['arm']=='all' else 'ABC']=r['bias']
    for r in records:
        e=r['event']
        if e=='capture':
            q=r['case']
            require(q not in captures and r['rows']==48*r['tokens'] and
                    r['raw']==520*r['rows'] and r['checks']>=r['margin_pairs']>0 and
                    r['bytes']==72+12*r['checks'] and r['indexed']==r['bytes']+4*r['checks']
                    and r['margin_indexed']==r['margin']==8*r['margin_pairs'],'accounting')
            captures[q]=r
            trials[q]=[]
        elif e=='closed':
            q=r['case']
            require([x['arm'] for x in trials[q]]==ORDER and r['count']==16 and
                    r['bias']==anchors['base'] and r['peel']==target['BC'] and q not in closes,'peel')
            closes[q]=r
        elif e=='branch':
            q=r['case']
            k=r['arm']
            require(q not in closes,'closed')
            src=captures[q]['base']
            fresh,step,delayed=r['fresh'],r['step'],r['delayed']
            a=[src[key]==fresh[key] for key in ['state','logits','top']]
            b=[delayed[key]==step[key] for key in ['state','logits','top']]
            require(a==r['prefix_matches'] and b==r['next_matches'],'observations')
            good=src['route']==fresh['route']
            require(good==r['accept']==r['scores'] and (not r['margin'] or good),'prediction')
            require(not good or all(a+b),'unsafe hit')
            require(k!='base' or (good and r['changed']==0),'repeat')
            require((k=='base')==(r['changed']==0) and
                    target.setdefault(k,r['target'])==r['target']==anchors.get(k,r['target']),'program')
            require(src['bytes']==fresh['bytes']>=src['copied']==fresh['copied']>0,'state')
            require(all(math.isfinite(r[key]) and r[key]>=0 for key in
                        ('install','identity_s','witness_s','margin_s','score_s','copy_s')),'clocks')
            trials[q].append(r)
    expected={s+str(i) for s in ('facts','other') for i in range(8)}
    require(set(trials)==set(closes)==expected and len(set(target.values()))==16,'grid')
    require(len({r['binding'] for r in captures.values()})==16,'binding')
    return list(captures.values()),[r for q in sorted(trials) for r in trials[q]],final


def report(label):
    caps,rows,end=verify(label)
    print('# Checking whole-prefix equivalence on sixteen development inputs\n')
    print('| Scope | Pairs | Exact admits | Conservative admits | Different cache | Different next logits after one shared token | Different greedy choice after it |')
    print('|---|---:|---:|---:|---:|---:|---:|')
    count=lambda rs:sum(x['accept'] for x in rs)
    total=lambda rs:sum(x['margin'] for x in rs)
    dif=lambda rs,k,i:sum(not x[k][i] for x in rs)
    for s in ('facts','other','combined',*ORDER):
        group=[r for r in rows if s=='combined' or r['case'].startswith(s) or s==r['arm']]
        print(f"| {s} | {len(group)} | {count(group)} | {total(group)} | "
              f"{dif(group,'prefix_matches',0)} | {dif(group,'next_matches',1)} | {dif(group,'next_matches',2)} |")
    agg={k:sum(r[k] for r in caps) for k in SUMS}
    print(f"\nAcross 16 prefixes the exact test used {agg['checks']:,} witnesses for {agg['margin_pairs']:,} "
          f"expert pairs. Serialized bytes {agg['bytes']:,}.\n")
    print('| Method | Indexed bytes summed | Median check (ms) | Median build after trace capture (ms) |')
    print('|---|---:|---:|---:|')
    for name,code,key,timer in [('Direct rerank','raw','score_s',None),('Margin','margin_indexed','margin_s','margins'),
                                ('Witnesses','indexed','witness_s','compress')]:
        query=median(r[key] for r in rows)*1000
        time=median(r['setup']+r[timer] for r in caps)*1000 if timer else 0.
        print(f"| {name} | {agg[code]:,} | {query:.3f} | {time:.3f} |")
    extra=count(rows)-total(rows)
    useful=count(rows)>16 and dif(rows,'next_matches',1)>0
    layout=useful and extra>0 and agg['indexed']<agg['raw']
    print(f"\nEvery recorded route prediction agreed with native replay. Nontrivial check passed {useful}. "
          f"Additional admits over the margin table {extra}. Layout gate passed {layout}.")
    print(f"\nMedian single-lane prefill {1000*median(r['fresh']['prefill'] for r in rows):.2f} ms. "
          f"Median cache identity check {1000*median(r['identity_s'] for r in rows):.2f} ms. "
          f"Median branch copy {1000*median(r['copy_s'] for r in rows):.2f} ms. "
          f"Median install {1000*median(r['install'] for r in rows):.3f} ms. "
          f"Max cache {max(r['base']['bytes'] for r in caps):,} bytes. "
          f"Max evaluation copy {max(r['base']['copied'] for r in caps):,} bytes. "
          f"Process peak {end['peak_kib']:,} KiB. Grid time {end['seconds']:.2f} seconds.")


if __name__=='__main__':
    report(sys.argv[1] if len(sys.argv)>1 else 'prefix01')
