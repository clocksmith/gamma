"""Derived, including all exceptions and timing boundaries."""
from pathlib import Path
from statistics import median
from judge import read,verify,pooled,SITES,NEW,ARMS,FLOORS
def pct(v):
    return f'{100*v:.4f}%'
def table(titles,rows):
    def display(v):print('| '+' | '.join(map(str,v))+' |')
    display(titles)
    display(['---']+['---:']*(len(titles)-1))
    for row in rows:display(row)
    print()
def show():
    root=Path('measured')
    data=read('verdict.json')
    rows=verify(root)
    pm=data['primary']
    print('# How much of the change lies outside the original circles?\n')
    print("Errors are relative norms of the changes. The common denominator is the norm of the nine adapters' direct integer updates, calculated separately within each row of the table. A smaller actual error is better. A larger lower bound rules out more accurate approximations. The phases are unconstrained in the ideal calculation. Every real application used 21,760 bytes. See the [derivation](BOUND.md).\n")
    for title,panel in [('Thirteen additional projections',pm),('All twenty common projections',data['all'])]:
        print('## '+title+'\n')
        print('Layers '+', '.join(map(str,panel['sites']))+'. Sum squared norms before taking the ratio.\n')
        stats=list(panel['releases'].values())
        table(['Source','Ideal lower','Ideal upper','Lift lower','Q14 lower','Four-step lower','Gain lower','Rounded gain lower',*ARMS],
             [(v['repo'].split('/')[-1],*[pct(v['relative'][a]) for a in (*FLOORS,*ARMS)]) for v in stats])
        table(['Programs beating the bound','Pure phase','Integer lift','Integer Q14','Four Q14 steps','Gain','Rounded gain'],
            [(a,*[sum(k in v['below'][a] for v in stats) for k in ('ideal','lift','q14','four','gain','rounded_gain')]) for a in ARMS])
        print('Individual cases where the fixed four-bit rank-eight LoRA could **not** be shown to beat a bound are listed by release index / layer. A tie counts here. A missed exclusion does not establish that any real program reached the bound.\n')
        for name,lst in panel['exceptions'].items():
            print(f'* {name} ({len(lst)}) — '+(', '.join(lst) or 'none'))
        print()
    print('## Transfer against the unrounded target\n')
    print('Secondary comparison with the actual real adapter update as target, using only the thirteen additional layers. The relative errors below are computed in FP64. The phase gain requirement was a ratio at most 0.99 against the vector code in each publisher group.\n')
    table(['Release',*ARMS,'Best control'],[(v['repo'].split('/')[-1],*[pct(v['real'][a]) for a in ARMS],v['conventional'])
                                         for v in pm['releases'].values()])
    table(['Publisher','Phase / vector','Phase / best control','Live / field'],
          [(p,*[f"{v[k]:.6f}" for k in ('phase_vector','phase_best','live_field')]) for p,v in pm['groups'].items()])
    print('## Every matrix\n')
    table(['Release / layer',*FLOORS,*ARMS],[(f'[{j} / {s}](measured/{s}/{j:02d}.json)',
        *[pct(pooled([v])['relative'][k]) for k in (*FLOORS,*ARMS)]) for (j,s),v in rows.items()])
    print('## Costs\n')
    t=read(root/'timing.json')
    print('Medians in milliseconds over all 180 targets. Fitting includes the SVD and, where used, the common code preparation. The field and live versions use the same phase fit. Verification includes the relevant hash checks. Installation includes simultaneous measurement against the float target. The oracle is a bound without a runnable deployment. No execution time here is a model-level prompt latency.\n')
    table(['Arm','Fit','Install','Reverse','Largest expanded factors (bytes)'],[
        (a,*[f'{1000*median(values):.2f}' for values in (
            [v['svd_s']+v['arms'][a]['fit']['fit_s'] for v in rows.values()],
            [v['arms'][a]['apply']['total_s'] for v in rows.values()],
            [v['arms'][a]['undo']['total_s'] for v in rows.values()])],
         max(v['arms'][a]['apply']['expanded_bytes'] for v in rows.values())) for a in ARMS])
    print(f"The complete process took {t['elapsed_s']:.1f} seconds with peak process RSS {t['peak_rss']:,} in system units on {t['platform']} (bytes on macOS and KiB on Linux). Each integer lattice uses 14,155,776 bytes and 9,216 scale bytes. The phase dictionary uses 18,356 bytes shared across projections. The scorer holds the adapter and an FP64 target (56,623,104 bytes), activation-free numerical workspace, a transient reference merge for the geometry calculation only, and temporary work tiles. The inverse uses the packet, its algorithm, the grid and integrity metadata. Measurement overheads are not a bound on serving memory.")
if __name__=='__main__':show()
