"""Recount the 28-intent screen. No private requests or model needed."""
from collections import Counter
from pathlib import Path
import json
from cheap_index import check,NAMES,SHA


def recount():
    r=json.loads((Path(__file__).parent/'receipts/index01.json').read_text())
    check(r['source']==SHA and r['names']==NAMES and len(r['support'])==28 and
          80<=min(r['support'])<=max(r['support'])<=100 and len(r['test'])==64,'split')
    print('# Public training-source intent screen\n')
    print(f"Each column scores 448 utterances. {sum(r['support'])} unique eligible requests in all 28 groups. "
          f"Minimum per intent {min(r['support'])}. NumPy, SciPy and scikit-learn {' / '.join(r['versions'])}.\n")
    print('| Examples each | Word features | Char features | Nearest | Mean | Ridge 0.1 | Ridge 1 | Best |')
    print('|---:|---:|---:|---:|---:|---:|---:|---:|')
    for k,run in zip([4,8,64],r['scores'],strict=True):
        check(run['per_intent']==k and len(run['fit'])==64,'fit')
        hits=[]
        errs=[]
        for method,(name,counts) in zip(['nearest','mean','ridge 0.1','ridge 1.0'],run['results'],strict=True):
            check(name==method and len(dict(counts))==len(counts),'result')
            x=Counter()
            misses=Counter()
            hit=0
            for i,n in counts:
                check(0<=i<784 and 0<n<=16,'index')
                a,b=divmod(i,28)
                x[a]+=n
                if a==b:
                    hit+=n
                else:
                    misses[tuple(sorted((NAMES[a],NAMES[b])))]+=n
            check(x=={i:16 for i in range(28)},'support')
            hits.append(hit)
            errs.append(misses)
        best=max(hits)
        print(f"| {k} | {run['sizes'][0][0]:,} | {run['sizes'][1][0]:,} | "
              +' | '.join(map(str,hits))+f" | {best/448:.2%} |")
    print(f"\nMaximum remaining gain in the richest condition {(448-best)/448:.2%}. Ten points possible — {best*10<=448*9}.\n")
    print('Largest unordered confusions for the best rich index, first method on ties.\n')
    for (a,b),n in errs[hits.index(best)].most_common(5):
        print(f'* {a} and {b} — {n}')


if __name__=='__main__':
    recount()
