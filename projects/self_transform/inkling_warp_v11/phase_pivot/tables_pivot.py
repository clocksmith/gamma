"""Movement, rank, timing and promotion criteria. No training code."""
from statistics import median
import audit_pivot as a


def emit(labels,xs):
    print()
    print('| '+' | '.join(labels)+' |')
    print('|'+'---|'*len(labels))
    for row in xs:
        a.need(len(row)==len(labels))
        print('| '+' | '.join(map(str,row))+' |')


def grouped(vals):
    g={}
    for r,v in zip(records,vals,strict=True):g.setdefault(r['owner'],[]).append(v)
    return a.geo(a.geo(group) for group in g.values())


def rates(t):return ', '.join(map(str,t))


def sec(xs):return f'{median(xs):.4f}'
def ms(xs):return f'{1000*median(xs):.2f}'


def main():
    global records
    v=a.grade()
    a.need(v==a.read('verdict.json'))
    records=v['results']
    print('# Back-training on three layers of nine published adapters')
    print('\n[Release numbers](../peft_live/SPECTRA.md) follow the frozen numerical roster. Each release contributes one observation after pooling the full squared errors and target energies over layers 8, 14 and 20. For publisher means, each of the three harness-hub entries contributes a third of one log observation. Error is a percentage of the Frobenius norm of the published change. Smaller is better.')
    emit(['Release','Phase','Lowest other','Other error','Phase / other','Overall lowest'],
        [[r['index'],f"{100*r['relative']['phase']:.5f}%",r['rival'],f"{100*r['relative'][r['rival']]:.5f}%",
          f"{r['ratio']:.6f}",r['winner']] for r in records])
    print('\nThe ratios compare against the best other method per release. The final two columns are separate tests for a useful reduction and closeness.')
    emit(['Publisher','Ratio','At most 0.99','At most 1.01'],
        [[p,f'{r:.6f}',r<=.99,r<=1.01] for p,r in v['by_owner'].items()])
    print('\n## Relative errors for every method')
    for name,title in [('relative','After applying the actual Q16 change'),('continuous','Decoded factors before the final lattice rounding')]:
        print('\n### '+title)
        emit(['Method','Grouped']+[str(i) for i in range(1,10)],[
            [m,f"{100*grouped([x[name][m] for x in records]):.5f}",*[f"{100*x[name][m]:.4f}" for x in records]]
            for m in a.ALL])
    data=[a.read(a.ROOT/str(s)/f'{j:02d}.json') for s in a.LAYERS for j in range(1,10)]
    print('\n## Fitting and independent replay')
    print('\nEach row summarizes 27 full matrices. Relative target errors from the rank bound and nearest unconstrained grid are pooled by squared error and energy within a release, then averaged geometrically by publisher. The rank bound applies before final rounding only. Grid is the distance to the independently nearest Q16 steps. Changes are summed over the 27 first installs, excluding the repeats. Bytes count expanded factor arrays in binary64.')
    def pooled(m,term):
        out=[]
        for j in range(1,10):
            part=[x for x in data if x['index']==j]
            num=sum(term(x['arms'][m]) for x in part)
            out.append((num/sum(x['ss'] for x in part))**.5)
        return f'{100*grouped(out):.5f}%' if min(out)>0 else 'includes zero'
    fmt=[]
    time=[]
    for m in a.ALL:
        rows=[x['arms'][m] for x in data]
        ranks=[x['witness']['rank'] for x in rows]
        fmt.append([m,f'{min(ranks)}–{max(ranks)}',pooled(m,lambda y:y['svd_tail']),
           pooled(m,lambda y:y['witness']['nearest']),pooled(m,lambda y:y['witness']['rounding']),
           f"{sum(y['witness']['changed'] for y in rows):,}",sum(y['witness']['near_ties'] for y in rows),
           f"{max(y['apply']['expanded_bytes'] for y in rows):,}"])
        def cumulative(x,y):
            cost=x['svd_s']+y['fit_s']
            if m not in a.ALL[:2]:cost+=x['menu_s']
            if m in a.ALL[4:]:cost+=x['arms']['free']['fit_s']
            return cost
        time.append([m,sec([r['fit_s'] for r in rows]),
                 sec([cumulative(x,y) for x,y in zip(data,rows)]),
                 ms([r['witness']['seconds']+r['extra_decode_s'] for r in rows]),
                 *(ms([r[k]['total_s'] for r in rows]) for k in ('apply','undo','repeat','back'))])
    emit(['Method','Ranks','Rank bound','Grid','Rounding alone','Changed','Near ties','Max bytes'],fmt)
    print('\nThe independent check sums in another order. For cells within 1e−8 of a rounding tie it checks the alternate sum against the declared product and defers to that product for the final comparison.')
    print('\n### Median seconds to fit and milliseconds to deploy a single projection')
    print('\nThe first timing is local to the optimizer. Cumulative includes the shared decomposition, candidate menu and initial free path as appropriate. Witness is an additional read-only check including its decode. First install includes the public squared error calculation. Every transition checks digests and preflights the full site.')
    emit(['Method','Local s','Cumulative s','Witness ms','Install ms','Undo ms','Repeat ms','Undo ms'],time)
    print('\n## Which candidates survived?')
    print('\nCounts pool every visit. Pair choices are unchanged, identity, first alternative, second alternative. Single choices are unchanged, ordinary, midway, extrapolated. A fallback uses the two original single updates on a singular pair. Each iteration also uses singles for odd ranks. The final column measures errors in the proposed unquantized change of basis.')
    counts=[]
    for m in a.ALL[4:]:
        z=[x['arms'][m]['training'] for x in data]
        def cols(key):return [sum(v) for v in zip(*(y[key] for y in z))]
        counts.append([m,rates(cols('pair')),rates(cols('one')),sum(y['fallback'] for y in z),
          sum(cols('calls')),sum(y['checked'] for y in z),f"{max(y['max_relative'] for y in z):.3g}"])
    emit(['Method','Pairs','Singles','Fallback','Vector fits','Basis checks','Max difference'],counts)
    x=a.read(a.ROOT/'resources.json')
    print(f"\nClock time was {x['seconds']:.2f} s, including {x['read_s']:.2f} s reading the three initial states and {x['public_s']:.2f} s acquiring the pinned factors. The process peaked at {x['peak']:,} bytes. The packets each cost 21,760 bytes, in addition to the indicated static tables and workspace. No prompts or model answers were used.")


if __name__=='__main__':main()
