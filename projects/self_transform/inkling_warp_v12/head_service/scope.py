"""Cost decomposition of the same 32 turns. Never changes their grading."""
import json
from pathlib import Path
from statistics import median
import sys

HERE=Path(__file__).resolve().parent
BILLS=('ready','bf16','cold')
ARMS='MIFL'


def load(path):
    return json.loads(path.read_bytes())


def measure(t,g,p):
    if not (all(type(v) is int for v in (t,g,p)) and 0<p<=g<=t):
        raise ValueError('invalid projection or generation time')
    saved=t-g+p
    return dict(ns=t,generation_ns=g,projections_ns=p,eliminated_ns=saved,share=saved/t,
                remaining_ns=g-p,short_ms=max(0,t-20*saved)/2e7)


def report(summary,docs):
    keys={f'{j:02d}-{arm}' for j in range(1,9) for arm in ARMS}
    if set(docs)!=keys or set(summary['per_turn'])!=keys:
        raise ValueError('incomplete rounds')
    if not summary['all_tokens_same'] or len({x['work']['output_ids'] for x in docs.values()})!=1:
        return dict(comparable=False,reason='different tokens')
    arms={}
    for arm in ARMS:
        turns=[docs[f'{j:02d}-{arm}'] for j in range(1,9)]
        measured={}
        for bill in BILLS:
            rows=[]
            for d in turns:
                p=d['projection']
                if p['calls']!=7*p['steps'] or not p['steps'] or d['method']!=arm:
                    raise ValueError('wrong projection trace')
                rows.append(measure(d[bill+'_ns'],d['inference_ns'],round(p['seconds']*1e9)))
            for key in (bill,'inference','projections'):
                raw=[v['ns' if key==bill else ('generation' if key=='inference' else key)+'_ns'] for v in rows]
                rec=summary['arms'][arm]['timing'][key]
                if rec!=dict(total_s=sum(raw)/1e9,median_ms=median(raw)/1e6,max_ms=max(raw)/1e6):
                    raise ValueError('independent timing mismatch')
            measured[bill]=dict(rounds=rows,median=median(v['share'] for v in rows),
                maximum=max(v['share'] for v in rows),short_min_ms=min(v['short_ms'] for v in rows),
                enough=sum(20*v['eliminated_ns']>=v['ns'] for v in rows))
        arms[arm]=measured
    return dict(comparable=True,arms=arms)


def show(s):
    print('# Fraction of request time inside the measured operations\n')
    if not s['comparable']:
        print('No matched decomposition. The generated tokens differed.')
        return
    print('Imagine that the three timed projection bodies and all work outside generation '
          'take zero time. Keep the rest of generation unchanged. See the [assumptions](ACCOUNTING.md). '
          'The table gives the fraction of the measured window that would disappear in this calculation.')
    print('\n| Method | Window | Median % | Maximum % | Rounds reaching 5% | Smallest shortfall (ms) |')
    print('|---|---|---:|---:|---:|---:|')
    for arm in ARMS:
        for bill in BILLS:
            q=s['arms'][arm][bill]
            print(f"| {arm} | {bill} | {q['median']*100:.3f} | {q['maximum']*100:.3f} | "
                  f"{q['enough']}/8 | {q['short_min_ms']:.2f} |")
    print('\nM uses embedded recovery, I uses an index, and F and L use unmerged LoRA. '
          'Shortfall gives the additional time that would have to disappear elsewhere to reach 5%. '
          'See [individual rounds](scope.json) and [measured comparisons](TABLES.md). '
          'This secondary calculation was added after the first single-order replay.')


if __name__=='__main__':
    if sys.argv[1:]==['--table']:
        show(load(HERE/'scope.json'))
    elif not sys.argv[1:]:
        audit=load(HERE/'recount.json')
        data={k:load(HERE/'head-session'/(k+'.json')) for k in audit['per_turn']}
        print(json.dumps(report(audit,data),allow_nan=False,indent=1,sort_keys=True))
    else:
        raise SystemExit('usage: python3 -B scope.py [--table]')
