"""Summaries use integer totals over sixteen shifts, not selected prompts."""
from pathlib import Path
import json


def read(p):return json.loads(Path(p).read_bytes())
def tag(k):return ''.join(v for j,v in enumerate('ABCD') if (k>>j)&1)
def count(x):return f'{x/16:,.4f}'
def emit(h,data):
    print()
    print('| '+' | '.join(h)+' |')
    print('|'+'---|'*len(h))
    for row in data:
        if len(row)!=len(h):raise ValueError('table width')
        print('| '+' | '.join(map(str,row))+' |')


def main():
    v=read('verdict.json')
    t=read('trial.json')
    print('# Optimizing the placement rule on observed Inkling histograms')
    print('\nEach number of changes below is the average over the 16 common shifts of the requested label. A through D correspond to releases 1, 2, 6 and 9. The floor is an integer certificate divided by 16. Fit is the price of an explicit decoder. Fixed is the original rule and Product has the best of all 14 groups by shape. The last column asks whether a saving of one million is feasible against Product.')
    emit(['State','Floor','Fit','Fixed','Product','Fit saving','Maximum possible saving at most','Million'],
        [[tag(p['mask']),*(count(p[k]) for k in ('floor','fit','phase','product','saving','max_gain')),p['status']] for p in v['states']])
    print('\n## Bounds and reuse')
    print('\nFor the first two columns, excess is an upper bound as a percentage of the optimum. A different rule can be chosen on each row. The last two columns instead apply the **same 86 bytes** learned on A to every distribution. A positive saving means the new rule used fewer changes than Fixed.')
    emit(['State','Fixed excess','Fit excess','Open gap','Learned on A','Saved vs fixed'],
        [[tag(p['mask']),*(f"{100*(p[n]-p['floor'])/p['floor']:.6f}%" for n in ('phase','fit')),
            count(p['fit']-p['floor']),count(p['transfer']),count(p['phase']-p['transfer'])] for p in v['states']])
    print('\n## The three fitted pieces')
    print('\nThe number denotes the count of ternary axes. The link gives the full conditional program and dual certificate. LP and MIP statuses are the numerical solver status or a dash when skipped. Only independent integer checks can close a gap.')
    items=[]
    for n in (2,3,4):
        for p in v['states']:
            k=p['mask']
            f=f'prices/t{n}-state{k:02d}.json'
            y=read(f)
            items.append([f'[{tag(k)}]({f})',n,y['used'],y['lp'],y['mip'] if y['mip'] is not None else '—',
                          count(y['upper']-y['lower']),len(bytes.fromhex(y['turns'])),f"{y['seconds']:.3f}"])
    emit(['State','Shape','Choice','LP','MIP','Gap','Bytes','Solve s'],items)
    print(f"\nTraining took {t['seconds']:.3f} seconds in one CPU process with peak RSS of {t['peak']:,} bytes. This excludes the independent certificate checker. No new model evaluation was involved.")
    print('\n## Gates')
    emit(['Gate','Result'],[
        ('Million on A',v['A']),('Fixed within 0.25% everywhere',v['fixed_close']),
        ('Fit within 0.25% everywhere',v['fit_close']),
        ('Strict savings on all fourteen other distributions with A alone',v['transfer_all']),
        ('Number of states with zero gap',v['closed'])])


if __name__=='__main__':main()
