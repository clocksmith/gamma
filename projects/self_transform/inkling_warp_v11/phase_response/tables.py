"""Render the model-independent readout and cost summary."""
from score_response import CANDIDATES,ALL,NEW,SITES,read,load,geo
from pathlib import Path
from statistics import median
import math

def table(columns,rows):
    print('| '+' | '.join(columns)+' |')
    print('|'+'---|'+'---:|'*(len(columns)-1))
    for row in rows:
        assert len(row)==len(columns)
        print('| '+' | '.join(map(str,row))+' |')
    print()
def pct(x):return f'{100*x:.3f}%'
def f(x):return f'{x:.4f}'
def ms(x):return f'{1000*x:.2f}'
def present(result,folder):
    a=load(folder/'fit')
    b=load(folder/'transfer')
    m=read(folder/'timing.json')
    front=result['primary']
    chosen=result['selection']['winner']
    print('# Errors on changes inside Inkling\n')
    print('Smaller is better. An entry of 100% is the error of deleting the original adapter change entirely. An uncompressed unmerged adapter scores zero by definition here. Direct is its nearest rounding in the same integer weight grid. Other rows use 21,760 bytes per projection. Weight and response are relative Frobenius errors, computed from the realized integer displacement. This study tests compression with a fixed input to each projection. It does not measure response quality of the whole model.\n')
    print('## Choice on the calibration questions\n')
    print('Geometric means over the 27 earlier targets, using only the neutral questions. Only the three named paired families can win. The entire bank of 630 packets was fixed before reading the other inputs.\n')
    table(['Map','Calibration error','Selected'],[(x,pct(result['selection']['development'][x]),'yes' if chosen==x else '') for x in CANDIDATES])
    print('## Results on the four additional sites\n')
    print('Each release pools squared errors and target energies over layers 5, 12, 15 and 21. Layer 12 and 15 contribute all three passes. The table averages the resulting errors geometrically over nine releases. Fit precedes the change of questions. Historical measures the parcel inputs on the three older layers. The last column is the count of releases on which this option reduces parcel response error over the weight-only geometric fit on the four new sites.\n')
    table(['Method','Fit response','Parcel response','Weight','Historical response','Improved of 9'],[
        (arm,pct(result['calibration']['by_arm'][arm]['response']),pct(front['by_arm'][arm]['response']),
         pct(front['by_arm'][arm]['weight']),pct(result['prior']['by_arm'][arm]['response']),
         sum(x['scores'][arm]['response']<x['scores']['geometric']['response'] for x in front['releases']))
        for arm in (*ALL,'direct')])
    print('For each public adapter the strongest eligible comparator gets the lowest parcel response error among all seven controls. The same comparator supplies the weight error. These ratios are the chosen program divided by its competitor. A ratio of 1 is a tie.\n')
    table(['Release','Best control','Response control',chosen,'Response ratio','Weight ratio'],[
        (r['repo'],r['control'],pct(r['scores'][r['control']]['response']),pct(r['scores'][chosen]['response']),
         f(r['ratio']['response']),f(r['ratio']['weight'])) for r in front['releases']])
    print('## Decision by publisher\n')
    print('Combine log ratios from releases by the same publisher first. The family has to win in all seven groups. The two numeric limits apply to the mean over the groups.\n')
    table(['Publisher','Response ratio','Weight ratio'],[
        (publisher,f(r['response']),f(r['weight'])) for publisher,r in (*front['groups'].items(),('Geometric mean',front['ratios']))])
    table(['Requirement','Observed','Pass'],[
        ('Lower in all seven',front['wins'],result['gates']['every_publisher']),
        ('Response ratio at most 0.95',f(front['ratios']['response']),result['gates']['response']),
        ('Weight ratio at most 1.05',f(front['ratios']['weight']),result['gates']['weight']),
        ('Exact inverse checks',result['inverses'],result['inverses']==1260),
        ('Overall','Response test',result['pass_response'])])
    print('## Where the error occurs\n')
    print('Geometric mean relative parcel response error over the nine adapters at each projection, in percent. Earlier sites come first. Subsequent rows separate the three recurrent passes. These are repeated measurements on the same underlying examples.\n')
    layers=result['layer_transfer']
    rows=[(s,*[pct(layers[str(s)][arm]['response']) for arm in (*ALL,'direct')]) for s in SITES]
    for site in (11,17,12,15):
        for j in range(3):
            def err(arm,r):
                num=r['direct_errors'] if arm=='direct' else r['arms'][arm]['apply']['errors']
                return math.sqrt(num[j]/r['energy'][j])
            rows.append((f'{site} / {j+1}',*[pct(geo(err(arm,b[site,k]) for k in range(1,10))) for arm in (*ALL,'direct')]))
    table(['Layer / pass',*ALL,'direct'],rows)
    print('## Preparation, storage and reconstruction\n')
    print('The six matched families get the same block search. Nonidentity counts exclude amplitude-only changes. A head can use both. Fit times include the additional common solver setup for each arm as if it ran alone. Every algorithm uses the initial SVD. Only the geometric fit includes its own five-sweep preparation instead of response calibration. Fixed-width programs do neither. The cost rows use the median of the 63 fits, and the median of both application passes across those fits. All increments were measured in the same process. Commit includes the reference comparison and is not pure deployment latency. Initial hashing is included in Decode. Final hashing is included in Total. Undo preflight also computes the prospective restored digest.\n')
    rows=[]
    for arm in ALL:
        fits=[v['fit'][arm] for v in a.values()]
        fit_s=median(r['svd_s']+(r['common_s'] if arm in ALL[3:] else 0.)+r['fit'][arm]['fit_s'] for r in a.values())
        deployments=[r['arms'][arm] for panel in (a,b) for r in panel.values()]
        def med(kind,k):return median(r[kind][k] for r in deployments)
        rows.append((arm,median(q['terms'] for q in fits),sum(q.get('blocks',0) for q in fits),
            sum(q.get('changed_shapes',0) for q in fits),sum(q.get('changed_amplitudes',0) for q in fits),
            max(r['apply']['expanded'] for r in deployments),f(fit_s),
            *[ms(med('apply',k)) for k in ('decode_s','preflight_s','commit_measure_s','total_s')],
            ms(med('undo','total_s'))))
    table(['Method','Terms','Blocks','Shapes','Gains','Peak factor B','Fit s','Decode ms','Check ms',
           'Commit ms','Total ms','Undo ms'],rows)
    capture=read('checks/complete.json')
    checks=read('checks/verdict.json')
    print(f"On Jupiter the acquisition took {capture['elapsed_s']:.1f} s including model setup and adapter access, with {checks['digest_replays']} prior distributions reproduced by digest. It wrote {checks['total_bytes']:,} temporary bytes. The numerical study took {m['elapsed_s']:.1f} s on {m['platform']} including {m['grid_start_s']:.1f} s for initial checks and projections and {m['public_factor_s']:.1f} s for adapter acquisition. Peak process RSS in platform units was {m['peak_rss']:,} (bytes on macOS, KiB on Linux). The temporary packet bank occupied {m['bank_bytes']:,} bytes plus Python overhead. This is an experiment on the response to one projection at a time, so the bank is not an estimate of resident application memory.\n")
    print("Each row lattice needs 14,155,776 code bytes plus 9,216 scale bytes. The shared tables require 18,356 alphabet bytes and 6,144 optional permutation and sign bytes. The 16 amplitudes and 16 parameter levels use 256 more bytes in FP64. Indices, arithmetic constants, runtime and source code are additional. The updater reads blocks of 64 rows by 3,072 columns. A single FP64 work array of that size is 1,572,864 bytes. Multiple arrays can coexist. The held-out comparison also retains the exact float64 target (56,623,104 bytes), transient factors, activations and error terms. Those targets are unavailable to the inverse. All seven lattices are held during this study. There is no single-model servicing or latency result here.")
if __name__=='__main__':present(read('verdict.json'),Path('measured'))
