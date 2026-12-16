"""Apply the same repeatability and accounting rules to the three circuit screens."""
from contextlib import redirect_stdout
from hashlib import sha256
from io import StringIO
import json
import sys
import carry_report
import exchange_report
from paths_report import REFERENCE
from recount import RAW, score, require


def ledger(label):
    return [json.loads(line) for line in (RAW/(label+'.jsonl')).read_text().splitlines()]


def winner(first,order):
    v={r['arm'][:-1]:r['loss'] for r in first if r['event']=='selected'}
    require(set(v)==set(order),'arm coverage')
    return min(order,key=v.get)


def record(label,arm):
    rows=[x for x in ledger(label) if x.get('arm')==arm]
    def one(kind,a=arm):
        row,=[r for r in rows if r['event']==kind and a==arm]
        return row
    x,y=one('active'),one('closed')
    pick=one('selected')['packet']
    blob=(RAW/f'{label}_{arm}.bin').read_bytes()
    require(sha256(blob).hexdigest()==pick==x.get('sha_packet',x.get('packet')),'binding')
    with redirect_stdout(StringIO()):items=score(label,one,arm,REFERENCE)['items']
    hits={k for k,v in items.items() if v['pass_native']}
    learn=sum(r['seconds'] for r in rows if r['event'] in {'update','validation'})
    install=x.get('setup_s',x.get('install'))
    work=one('decode')['seconds']
    undo=y.get('undo_s',y.get('undo'))
    verify=y.get('verify_s',y.get('verify'))
    total=y.get('elapsed',y.get('seconds'))
    other=total-learn-install-work-undo-verify
    require(x['kept']==15-len(x['lost']) and min(learn,install,work,undo,verify,other)>=0,'ledger')
    title={'exchange':'feedback ','carry':'output ','breadth':''}[label[:-2]]
    return (title+arm,hits,x['kept'],len(blob),(learn,install*1000,work,undo*1000,verify,other,total))


def passes(group):
    scores=[len(t[1]) for t in group]
    return (len(group)==3 and min(scores)>=12 and max(scores)-min(scores)<=2
            and min(t[2] for t in group)==15)


def panel(source,first,repeat):
    with redirect_stdout(StringIO()):source.replay(first)
    mode=winner(ledger(first),source.KINDS)
    initial=record(first,mode+'1')
    more=len(initial[1])>=12 and initial[2]==15
    require(more==(repeat!='-'),'required repeat or stop')
    group=[initial]
    if more:
        with redirect_stdout(StringIO()):source.replay(repeat,mode)
        group.extend(record(repeat,mode+n) for n in '23')
    attempts=sum(ledger(x)[-1]['seconds'] for x in [first,repeat] if x!='-')
    return group,attempts


def show(groups):
    print('# Which families survive their training orders?\n')
    print('| Intervention | B | Functions /16 | Facts /15 | Passed every order | Whole screen s | Qualified |')
    print('|---|---:|---|---|---:|---:|---|')
    for rows,time in groups:
        require(len({q[3] for q in rows})==1,'size')
        hits=set.intersection(*(t[1] for t in rows))
        score=', '.join(str(len(t[1])) for t in rows)
        facts=', '.join(str(t[2]) for t in rows)
        count=str(len(hits)) if len(rows)==3 else '—'
        print(f"| {rows[0][0][:-1]} | {rows[0][3]:,} | {score} | {facts} | {count} | {time:.2f} | "
              f"{'yes' if passes(rows) else 'no'} |")
    print('\n| Fit | Update and validation s | Bind ms | Serve s | Drop ms | Verify s | Other s | Total s |')
    print('|---|---:|---:|---:|---:|---:|---:|---:|')
    for rows,_ in groups:
        for t in rows:print('|',t[0],'|',' | '.join(f'{v:.3f}' for v in t[4]),'|')
    print('\nWhole screens include other treatments and shared setup. Individual totals include probes in other time.')
    print('An entry shown once missed the first threshold. Only the first validation choice in each family can advance.'
          if any(len(g)==1 for g,_ in groups) else 'The entry checks required all displayed repetitions.')
    print('Eligible for the next coverage check.' if sum(passes(g) for g,_ in groups)>=2
          else 'One qualified family in these screens. Stop before selection.')


def main(first,second):
    base=[record('breadth01','attention'+s) for s in '123']
    require(passes(base),'original baseline')
    show([(base,ledger('breadth01')[-1]['seconds']),panel(exchange_report,'exchange01',first),
          panel(carry_report,'carry01',second)])


if __name__=='__main__':
    main(*sys.argv[1:])
