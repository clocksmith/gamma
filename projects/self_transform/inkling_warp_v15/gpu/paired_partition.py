"""Supplementary paired timing and CPU agreement, judged on the measured cases."""
from contextlib import redirect_stdout
from io import StringIO
import sys
from partition_report import ARMS, RAW, read, load, report
from warm_report import savings


def pairs(label):
    assert __debug__ and not label.endswith('check')
    with redirect_stdout(StringIO()):report(label)
    user=load(RAW/label/'events.jsonl')
    rows={(x['arm'],x['index'],x['round']):x for x in user if x['event']=='serve'}
    assert len(rows)==96
    print('# Timing within the split layout')
    print('\n| Method | Forward s | Reverse s | Tail inputs per order | Repeats | Full grade identical to CPU |')
    print('|---|---:|---:|---:|---:|---|')
    elapsed={}
    for a in ARMS:
        result=read(RAW/f'{label}_{a}.score.json')
        assert result['totals']['pass_native']==16
        ref=read(RAW/f'transfer01_base{a}.score.json')
        times=[[rows[a,i,r]['wall']/1000 for i in range(16)] for r in range(2)]
        elapsed[a]=[(x+y)/2 for x,y in zip(*times,strict=True)]
        tails=sum(rows[a,i,0]['count']-1 for i in range(16))
        assert all(rows[a,i,0]['logits']==rows[a,i,1]['logits'] for i in range(16))
        print(f"| {a} | {sum(times[0]):.3f} | {sum(times[1]):.3f} | {tails} | 16 | {'yes' if result==ref else 'no'} |")
    print('\nScheduled edit relative to each alternative. Resample the sixteen requests 20,000 times, keeping both orders together. Intervals are descriptive.')
    for a in ('shots','fresh'):
        better=sum(x<y for x,y in zip(elapsed['timed'],elapsed[a],strict=True))
        m,l,u=savings(elapsed['timed'],elapsed[a])
        print(f'\n* Against {a} {m:+.3f}% [{l:+.3f}, {u:+.3f}], faster on {better}/16.')
    print(f"\nDeliberate service pauses {sum(x['ms'] for x in user if x['event']=='window')/1000:.3f} s outside requests.")


if __name__=='__main__':
    pairs(sys.argv[1])
