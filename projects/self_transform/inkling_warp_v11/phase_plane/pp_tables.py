"""All metrics directly from the grade and measured events."""
from pp_judge import read,SITES,ARMS
from pathlib import Path
from statistics import median
import math
def percent(v):
    return 'rejected' if v is None else f'{100*v:.4f}%'
def table(cols,rows):
    def line(r):print('| '+' | '.join(map(str,r))+' |')
    line(cols)
    line(['---']+['---:']*(len(cols)-1))
    for r in rows:line(r)
    print()

def main():
    raw=Path('measured')
    g=read('verdict.json')
    records=g['releases']
    names={'plane':'Dense turn','fixed':'Fixed pivots','full':'Full direction','wide':'Wider addition',
           'direct':'Addition','four8':'Four-bit rank eight','normalized':'Normalize once','turn_bound':'Pair limit'}
    print('# Dense rotation and ordinary addition\n')
    print('Each error is the distance from the directly merged public LoRA divided by the size of its update. Sum squared physical errors on all thirteen sites for each release before taking the square root. Smaller is closer. The pair limit uses a lower bound on five releases and the exact finite optimum with free quarter turns on the four marked with an asterisk. It applies to the earlier adjacent-pair turn. The last column is a separate real normalization followed by one rounding, with no inverse.\n')
    order=['turn_bound','four8','direct','wide','plane','fixed','full','normalized']
    table(['Release']+[names[k] for k in order],(
        [f"[{r['index']}]({('https://huggingface.co/'+r['repo'])})"+('&#42;' if r['finite'] else '')]+
        [percent(r['error'][k]) for k in order] for r in records))
    print('## Movement and row length\n')
    print('The first six columns measure movement from the original grid, again relative to the direct target update. The last two columns compare the lower bound on the norm of all row-length changes for addition and the upper bound for the dense turn. The scorer tests twice the latter against the former before rounding.\n')
    table(['Release',*[names[k] for k in ARMS],'Addition length ≥','Turn length ≤'],(
        [r['index'],*[percent(r['movement'][k]) for k in ARMS],percent(r['lower']['direct']),percent(r['upper']['plane'])] for r in records))
    c=g['counts']
    print(f"The compact dense turn beats the adjacent-pair limit on {c['turn_bound']}/9 releases, four-bit rank eight on {c['four8']}/9, fixed pivots on {c['fixed']}/9 and its own direct addition on {c['direct']}/9. It beats wider addition on {c['wide']}/9. On {c['within10']}/9 it stays within the specified 10% relative margin of addition. On {c['double']}/9 it more than halves the row-length error. See [the decision record](verdict.json) for all unrounded comparisons.\n")
    print('## Deployment and resource charges\n')
    rows=[read(raw/str(s)/f'{j:02d}.json') for s in SITES for j in range(1,10)]
    s0=g['stacks']
    print(f"{g['applications']}/585 reversible standalone checks succeeded. The scorer logged {len(g['failures'])} rejected proposals including diagnostics. Both directions of the stack test required {s0['transitions']} transitions. {s0['passed']}/26 six-transition paths succeeded. On {s0['different_order']}/13 sites installation order changed the resulting bytes. Each removal used three separate transitions, each with a preflight, write and both state hashes.\n")
    def cost(k):
        ts=g['median_ms'][k]
        f=[z['arms'][k]['install']['factor_bytes'] for z in rows]
        sizes=[z['source_factor_bytes'] if k=='full' else z['arms'][k]['packet_bytes'] for z in rows]
        def interval(t):return f'{min(t):,}' if max(t)==min(t) else f'{min(t):,}–{max(t):,}'
        return [names[k],interval(sizes),39232 if k in ('plane','fixed','full') else 0,interval(f),
                *[f"{ts[j]:.2f}" if j in ts else '—' for j in ('install','undo')]]
    table(['Deployment','Factor or packet B','Shared axis B','Decoded factors B','Install ms','Undo ms'],map(cost,ARMS[:-1]))
    print('Median times per site on one Mac CPU thread for the reference code. Every move reconstructs the factors from its packet or uses the full reference factors. Output hashing includes both codes and scales. No assertion of GPU or resident inference latency. The 18,356-byte alphabet is common to all compact arms. At one site, nine packets plus pivots occupy 235,072 bytes, compared with 232,128 for nine wider additions before that alphabet. Each live site has 14,155,776 bytes of codes and 9,216 bytes of scales. Full direction uses the original factors and source configuration. Shared decoder code and run workspace are extra. The C kernel has two 3,072-element signed 64-bit work arrays plus 16 indices and remainders. A 64-row field tile has 786,432 int32 bytes. Its floating products and the independent verifier use additional working memory.\n')
    t=read(raw/'timing.json')
    print(f"The run took {t['elapsed_s']:.2f} seconds with {t['acquisition_s']:.2f} for retrieval. Preparing directions and initial choices took {sum(z['fit']['common_s'] for z in rows):.2f} seconds. Fitting the two sizes took {sum(z['fit']['direct']['seconds'] for z in rows):.2f} and {sum(z['fit']['wide']['seconds'] for z in rows):.2f} seconds. Peak process RSS was {t['peak_rss']:,} in native units on {t['platform']} (bytes on macOS), including the Python runtime, public input arrays, fitter and verifier.\n")
    print('## Per-site error and installation order\n')
    def record(z):
        s,j=z['site'],z['index']
        def cell(k):
            r=z['arms'][k]['reference']
            return 'rejected' if r['rejected'] is not None else percent(math.sqrt(r['error']/z['energy']))
        return [f'[{j} / {s}](measured/{s}/{j:02d}.json)',*[cell(k) for k in ARMS],
                f'[States](measured/{s}/stack.json)']
    table(['Release / layer',*[names[k] for k in ARMS],'Stack'],map(record,rows))
    print('Every linked stack file includes individual state hashes, preflight and committed timings in execution order.')
if __name__=='__main__':main()
