"""Check traffic arithmetic, program and trace identity without the private token streams."""
import json
from pathlib import Path
import sys


def report(run):
    r=Path("receipts")
    old=json.loads((r/f'{run}.profile.json').read_bytes())
    now=json.loads((r/f'{run}.memo.json').read_bytes())
    events=list(map(json.loads,(r/run/'events.jsonl').read_bytes().splitlines()))
    assert len(now)==len(old)==24
    labels='exact first6 last word pair same4 word16 pair16 same416 unbounded'.split()
    for prev,item in zip(old,now,strict=True):
        a,j=item['arm'],item['index']
        x=[v for v in events if v.get('kind')=='code' and v['arm']==a][j]
        assert x['page']['orders']==item['route']==prev['order']
        assert (a,j,item['count'],item['prompt'],item['case'])==(prev['arm'],prev['j'],x['count'],x['prompt'],x['case'])
        assert list(item['score'])==labels
        assert item['reference']==prev['policies']['answer']==item['score']['exact']['charge']
        assert item['score']['exact']['skipped']==0
        assert item['score']['first6']['skipped']==24*(item['count']-1)
        for y in item['score'].values():
            n=y['skipped']
            assert 0<=n<=96*(item['count']-1)
            extra=y['bytes']-n*4478976
            assert 0<=extra<=n*3732480 and extra%3732480==0
            assert y['charge']>=x['page']['readback']
    print('# Replacing a selected expert by its own earlier output\n')
    print('On the fixed trace with original answers, what could this avoid transferring?\n')
    print('| Rule | Fresh skips | Fresh GB | Saving | Timed skips | Timed GB | Saving | Examples skips | Examples GB | Saving |')
    print('|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|')
    eligible=[]
    for label in labels:
        row=[label]
        savings=[]
        for arm in ('fresh','timed','shots'):
            tests=[x for x in now if x['arm']==arm]
            assert [x['index'] for x in tests]==list(range(8,16))
            n=sum(96*(x['count']-1) for x in tests)
            c=sum(x['score'][label]['skipped'] for x in tests)
            y=sum(x['score'][label]['charge'] for x in tests)
            base=sum(x['reference'] for x in tests)
            savings.append(100*(1-y/base))
            row+= [f'{c}/{n}',f'{y/1e9:.3f}',f'{savings[-1]:.2f}%']
        print('| '+' | '.join(row)+' |')
        if label in ('word','pair','same4','word16','pair16','same416') and min(savings[:2])>=10:
            eligible.append(label)
    print('\n'+('Eligible for an error test in priority order. '+', '.join(sorted(eligible,key=['pair','same4','word','pair16','same416','word16'].index))+'.'
          if eligible else 'No bounded repeated-token rule saved ten percent in both compact arms.'))
    print('\nGB are simulated host submissions including address transfers. Skips count only expert evaluations after the first token prediction.')


if __name__=='__main__':
    report(sys.argv[1])
