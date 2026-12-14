"""Tables from the training and assessment receipts only."""
import json
from pathlib import Path


def table():
    a=json.loads(Path('rates.json').read_bytes())
    print('# Guaranteed independent bits per position\n')
    print('Each entry charges all 604 physical slots. Each profile uses 512 new blocks. A trit is a choice among three phases. Selection used the *other* 512 blocks in total, prior to assessing these 2,048 blocks.\n')
    print('| Construction | Seed | Total fit bits | Lowest across seeds | Highest across seeds |')
    print('|---|---:|---:|---:|---:|')
    names=[]
    for rec in a['selected']:
        name=rec['family']
        names.append(name)
        num=rec['seed'];h=rec['values']
        print(f'| {name} | {num} | {h[num]:,} | {min(h):,} | {max(h):,} |')
    print('\n| Endpoint probability | Graph | Systematic 2 | Systematic 3 | Better systematic per block¹ | Parity | Paired endpoints¹ | Physical ceiling¹ |')
    print('|---|---:|---:|---:|---:|---:|---:|---:|')
    for x in a['measurements']:
        values=[x['all'][k]['bits'] for k in names]
        values+=[x[k] for k in ('strong_ordinary','binary','balanced_free','volume')]
        print(f"| {x['num']}/{x['den']} | "+' | '.join(f"{v/x['total']:.5f}" for v in values)+' |')
    print('\n¹ The first marked column chooses a systematic code using cost-free hindsight. The last two convey the affected locations to the decoder for free and aggregate fractional bits. All three are favorable allowances. Parity has no tag.\n')
    print('| Endpoint probability | Relative | Shared default | Two free shifts | Quarter turns |')
    print('|---|---:|---:|---:|---:|')
    for x in a['measurements']:
        vals=[x['best'][k] for k in ('relative','shared','two_shifts','quarter')]
        print(f"| {x['num']}/{x['den']} | "+' | '.join(f"{v['bits_ceil']/x['total']:.5f} ({v['length']})" for v in vals)+' |')
    print('\nFor the smaller blocks, parentheses are the best group lengths per profile including one flag slot. We round the aggregate *up* to favor these alternatives. The allowance for shared default assumes one common phase remains available.\n')
    print('| Endpoint probability | Endpoint count | Graph bits | Parity fallback |')
    print('|---|---:|---:|---:|')
    for x in a['measurements']:
        g=x['all']['graph']
        print(f"| {x['num']}/{x['den']} | {x['endpoints']:,} | {g['bits']:,} | {g['pattern'][0]}/512 blocks |")
    print(f"\nCalibration took {a['elapsed_s']:.2f} s at {a['rss']:,} bytes process high water. Physical capacity screen {'allowed' if a['authorize'] else 'closed'} by the rate test. No model weights, answer quality or actual installation enter this result.")


if __name__=='__main__':table()
