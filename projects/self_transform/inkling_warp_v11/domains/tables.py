from fractions import Fraction as F
from domain_check import ANCHORS,PRIMARY,read,ADAPTERS,EXTERNAL

def pct(x):return f'{100*float(F(x)):+.2f}'
def render(report):
    counts=report['domain_counts']
    size=report['n']
    print('# Counts and sensitivity by source domain\n')
    print('Each column after N is a correct count. Best 8 is the best result of the eight original primary controls within the given domain, with knowledge of all its answers. Ranks 8 and 64 refer to the FP32 adapters trained from the regression solution. Rank 15 uses four bits. See the [method names](../bithead/METHOD.md) and the [complete comparison](../route/TABLES.md).\n')
    print('| Domain | N | BF01 | FQ01 | Best 8 | Rank 8 | Rank 15 | Rank 64 | External E8 | Binary | Ridge |')
    print('|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|')
    column=['BF01','FQ01','best','warm8','four15','warm64','E8','binary','ridge']
    by={}
    for d,c in counts.items():
        by[d]=[size[d]]+[max(c[k] for k in PRIMARY) if x=='best' else c[x] for x in column]
        print('| '+d.replace('_',' ')+' | '+' | '.join(map(str,by[d]))+' |')
    print('| Total | '+' | '.join(map(str,map(sum,zip(*by.values()))))+' |')
    print('\n## One sign per domain\n')
    print('Rates are percentage-point differences. Requests keeps the original mix. Equal weights gives each domain a tenth of the total. The next column gives domains won / tied / lost. The probability uses one Holm family of 16 for the primary comparisons only. Min to max is the range over all mixtures holding the empirical mix within each domain fixed. Omit one is the range obtained by dropping a single domain at a time with equal weights per remaining request.\n')
    for arm in ANCHORS:
        print(f'### {arm} minus comparator\n')
        print('| Other arm | Requests | Equal weights | W / T / L | Adjusted p | Min to max | Omit one |')
        print('|---|---:|---:|---:|---:|---:|---:|')
        entries=report['comparisons'][arm]
        for key in [*PRIMARY,*sorted(set(entries)-set(PRIMARY))]:
            v=entries[key]
            votes=' / '.join(map(str,v['votes']))
            p=str(float(F(v['adjusted']))) if 'adjusted' in v else '—'
            print(f"| {key} | {pct(v['item_mean'])} | {pct(v['equal_mean'])} | {votes} | {p} | {pct(v['lowest'])} to {pct(v['highest'])} | {pct(v['worst_drop'])} to {pct(v['best_drop'])} |")
        status='passed' if report['coarse_gate'][arm] else 'failed'
        print(f'\nThe retrospective criterion {status} for {arm}.\n')
    print('## Choosing comparators after seeing the answers\n')
    for k,options in [('eight',PRIMARY),('low_rank',ADAPTERS),('external',EXTERNAL)]:
        print(f"* {report['oracle'][k]['correct']} of 1,024 with a separate choice per domain among "+', '.join(options)+'.')
    print('\nAll equal maxima are listed in verdict.json. The pairs and breaks arrays there record corrected and newly incorrect requests in class order from panel.json. No classifier was retrained. A difference from this upper envelope does not represent a routing implementation.')

if __name__=='__main__':render(read('verdict.json'))
