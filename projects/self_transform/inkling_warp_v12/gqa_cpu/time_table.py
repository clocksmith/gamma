"""Independent phase timing table and operation costs."""
from pathlib import Path
import json,math,statistics

def read(name):return json.loads(Path(name).read_bytes())
def times(v):
    a=sorted(v)
    pct=lambda p:a[math.ceil(len(a)*p)-1]/1e6
    return [len(v),sum(x<20_000_000 for x in v),statistics.median(v)/1e6,pct(.9),pct(.99),max(v)/1e6]


def audit():
    q=read('amd-gqa.json')
    verdict=read('verdict-gqa.json')
    assert q['traces'][0]['sha']==q['traces'][1]['sha']==verdict['root']
    assert q['bits']==512 and q['threads']==6
    assert all(row['learned'] and row['payload']==4092 for row in q['menu'].values())
    assert tuple(q['menu'])==('A','B','C')
    print('# Changing three trained projections\n')
    print('These are CPU times in milliseconds on the model arrays. '
          'Each transition checks its complete destination. The second stream also checks the complete source. '
          'Percentiles above the median use the nearest rank. The 20 ms threshold applies to every primary transition.')
    print('\n| Recheck source | Transition | N | <20 ms | Median | p90 | p99 | Maximum |')
    print('|:--|:--|--:|--:|--:|--:|--:|--:|')
    for j,t in enumerate(q['traces']):
        r=t['records']
        def timing(select):return times([v['wall_ns'] for v in r if select(v)])
        for k,f in [('All',lambda v:True),('One instruction',lambda v:v['operations']==1),
                    ('Standalone installation',lambda v:not v['start']),('Return to base',lambda v:not v['dest']),
                    ('Remove first of three',lambda v:v['operations']==5),
                    ('Remove first of two',lambda v:v['operations']==3)]:
            n,small,*vals=timing(f)
            if k=='All':
                assert n==100 and small==verdict['checks'][j]['wall']['below']
                assert vals[-1]==verdict['checks'][j]['wall']['maximum']
            print('| '+('Yes' if t['both'] else 'No')+' | '+k+' | '+str(n)+' | '+str(small)+' | '+
                  ' | '.join(f'{v:.3f}' for v in vals)+' |')
    print('\n## What each move costs\n')
    print('| Recheck source | Bound suffices /100 | Decode and setup | Source tree | Extra preflight | Write and leaf hashes | Root and remaining costs |')
    print('|:--|--:|--:|--:|--:|--:|--:|')
    for t in q['traces']:
        r=t['records']
        fields=('prepare_ns','input_ns','preflight_ns','write_and_leaf_ns')
        per=[[*[v[k] for k in fields],v['wall_ns']-sum(v[k] for k in fields)] for v in r]
        assert min(min(row) for row in per)>=0
        print('| '+('Yes' if t['both'] else 'No')+' | '+str(sum(v['static'] for v in r))+' | '+
              ' | '.join(f'{statistics.median(column)/1e6:.4f}' for column in zip(*per))+' |')
    print('\nThese are medians of the separate intervals. Their sum can differ from the median wall time. '
          f"Registering {len(q['states'])} direct references took {q['register_ns']/1e9:.3f} s. "
          f"Checking the initial matrices when creating the first engine took {q['traces'][0]['open_ns']/1e6:.2f} ms. "
          f"The two final flat checks took {q['traces'][0]['close_ns']/1e6:.2f} and {q['traces'][1]['close_ns']/1e6:.2f} ms. "
          f"Process high water including matrix import was {q['peak_raw']/1024:.1f} MiB.")
    print('\nPrimary gate '+('passed' if verdict['checks'][0]['passed'] else 'failed')+'.')


if __name__=='__main__':audit()
