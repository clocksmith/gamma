"""Rebuild the geometric summary and check every full product independently."""
from pathlib import Path
import math, json, sys

def require(ok,what):
    if not ok:
        raise ValueError(what)
def load(path):
    return json.loads(path.read_text())

def measure(root=Path('.'),test_live=False):
    catalog=root.resolve().parent/'peft_check'
    pins=load(catalog/'pins.json')
    headers=load(catalog/'results.json')['rows']
    items=[]
    for j,(pin,h) in enumerate(zip(pins,headers,strict=True),1):
        s=load(root/'spectra'/f'{j:02d}.json')
        name=h['repo']
        require(s['repo']==pin['name']==name and s['commit']==pin['commit']==h['commit'],'revision')
        if j>=10:
            require(s['status']=='excluded' and not h['attention_only'] and h['experts'],'ineligible')
            continue
        file=pin['files']['adapter_model.safetensors']
        require(s['file_sha']==file['sha256'] and s['file_bytes']==file['size'] and s['status']=='audited','file')
        singular=s['singular']
        widths={f'model.layers.{i}.{g}.weight':min(h['rank'],desc['A'][1],desc['B'][0]) for g,desc in h['groups'].items() for i in desc['layers']}
        expected=set(widths)
        require(set(singular)==expected and len(expected)==h['targets'],'site manifest')
        ranks=[]
        energy={}
        for site,vals in singular.items():
            require(len(vals)==widths[site] and sorted(vals,reverse=True)==vals and
                    all(math.isfinite(x) and x>=0 for x in vals),'spectrum')
            ranks.append(sum(x>vals[0]*1e-6 for x in vals))
            energy[site]=math.fsum(x*x for x in vals)
        weight=math.fsum(energy.values())
        kept={str(k):math.fsum(x*x for vals in singular.values() for x in vals[:k])/weight if weight else None
              for k in [1,4,8,16]}
        entry=dict(index=j,name=name,file_bytes=file['size'],sha=file['sha256'],rank=h['rank'],commit=h['commit'],
                   count=len(expected),nonzero=sum(x>0 for x in ranks),smallest_rank=min(ranks),largest_rank=max(ranks),
                   squared_frobenius=weight,rank_capture=kept)
        if test_live:
            r=load(root/'receipts'/f'item-{j:02d}.json')
            require(r['name']==name and r['commit']==s['commit'],'different live revision')
            if r['status']=='tested':
                require(r['files']['model']['sha256']==s['file_sha'],'different binary')
                matched={f"model.layers.{d['layer']}."+d['name']:d['published_ss'] for d in r['distance']}
                require(matched.keys()==energy.keys() and len(matched)==len(r['distance']),'coverage')
                errors=[]
                for site,actual in matched.items():
                    a=energy[site]
                    require(math.isclose(a,actual,rel_tol=1e-8,abs_tol=1e-18),'norm mismatch at '+site)
                    errors.append(abs(actual-a)/max(1.e-10,a))
                entry.update(checked=len(errors),worst_normalized_difference=max(errors))
        items.append(entry)
    require(len(items)==9,'missing results')
    return dict(adapters=items,total_measured=sum(i['count'] for i in items),
                bytes=sum(i['file_bytes'] for i in items),total_nonzero=sum(i['nonzero'] for i in items),
                total_checked=sum(i.get('checked',0) for i in items))

def report(result):
    print('# Do the public factors actually change the matrices?')
    print()
    print('The independent NumPy reader verified {:,} bytes across nine public safetensors files. '
          'Of {:,} target matrices, {:,} have nonzero updates. '
          'A matrix is counted once even if its layer is used three times per request.'.format(
              result['bytes'],result['total_measured'],result['total_nonzero']))
    print()
    print('The percentages give the fraction of squared update norm retained by independently choosing the best low-rank approximation at each matrix. The same rank budget is applied at every matrix. No task score enters the calculation.')
    print()
    print('| Published revision | Declared rank | Numerical range | Nonzero | Rank 1 | Rank 4 | Rank 8 | Rank 16 |')
    print('|---|---:|---:|---:|---:|---:|---:|---:|')
    for row in result['adapters']:
        url=f"https://huggingface.co/{row['name']}/tree/{row['commit']}"
        fractions=' | '.join('–' if x is None else f'{100*x:.2f}%' for x in row['rank_capture'].values())
        print(f"| [{row['name']}]({url}) | {row['rank']} | {row['smallest_rank']}–{row['largest_rank']} | {row['nonzero']}/{row['count']} | {fractions} |")
    print()
    print(r'For each site, write the two thin QR decompositions as $B=Q_B R_B$ and $A^T=Q_A R_A$. The nonzero singular values of the update equal those of $(\alpha/r) R_B R_A^T$ because the outer factors preserve length. Numerical rank here counts singular values strictly above one millionth of the largest at that site. The reported range runs from the minimum to maximum over sites.')
    print()
    print('A strong concentration in a few directions need not imply that reducing rank preserves task decisions. [The model test](PLAN.md) uses the complete declared ranks. Funding and Prime have unsupported expert targets and were excluded before any factor download. See the [pinned header inventory](../peft_check/README.md).')

if __name__=='__main__':
    m=measure(test_live='--check-live' in sys.argv)
    if '--table' in sys.argv:report(m)
    else:print(json.dumps(m,indent=2,allow_nan=False))
