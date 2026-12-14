"""Readable capacity and lifetime comparisons from all 120 projections."""
from recap import read
from pathlib import Path

def table(h,rows):
    def printrow(v):print('| '+' | '.join(map(str,v))+' |')
    printrow(h)
    printrow(['---']+['---:']*(len(h)-1))
    for v in rows:printrow(v)
    if h[0]!='Possible initial values':print()

def main():
    g=read('verdict.json')
    root=Path('measured')
    f=read(root/'source.json')
    z=read(root/'projections.json')
    e=read(root/'environment.json')
    print('# An ordinary native merge with all rank factors resident\n')
    print(f"[Pinned release](https://huggingface.co/{f['repo']}/tree/{f['revision']}). The same {f['factor_bytes']:,} BF16 factor bytes and {f['projections']:,} active model bytes are present in every arm. The model is the 120 converted binary16 projections. Other checkpoint weights are unused. The reference changed {g['changed']:,} model words. Subtraction missed {g['submiss']:,} originals. Nearest eligible origin missed {g['snapmiss']:,}.\n")
    print(f"There are {g['aliases']:,} ambiguous cells. The full preimage product requires {g['index_bits']:,} bits, or {g['packed']:,} bytes with a single final pad. Independent byte streams per matrix require {g['separate_bytes']:,} bytes. The information still exists inside the program even with zero added persistent bytes.\n")
    print('## Which choices can carry every possible origin?\n')
    print('The second and third columns give integer floors of log₂ capacities. The fourth counts matrices sufficient by themselves. The last uses the full product across all sites without intermediate padding. Each rank has 32 components. The reflection row is an upper bound allowing both determinant signs.\n')
    table(['Choice','One / bits','Pooled / bits','Locally sufficient /120','Whole model'],(
        [k,f"{p['each']:,}",f"{p['floor_bits']:,}",p['sites'],'yes' if p['joint'] else 'no']
        for k,p in g['capacity'].items()))
    print('## Full installation and return\n')
    print('Times are seconds for the whole set in a single exclusive CPU run. Both directions include preflight, writing and state verification. The extra arithmetic audit independently multiplies the changed factors in their actual order. The discrepancy count compares that double product to the same factors in canonical order. The operations column counts component swaps, quarter turns or component rescalings at installation, depending on the method.\n')
    def row(k):
        v=g['results'][k]
        if 'rejected' in v:return [k,v['rejected']]+['—']*8
        return [k,v['matrices'],v['changed_factors'],f"{v['side']:,}",v['events'],v['product']]+[
            f'{v[j]:.2f}' for j in ('install','undo','elapsed','audit_s')]
    table(['Method','Restored','Factors changed','Index B','Operations','Product mismatches','Install','Undo','Both','Extra audit'],
          [row(k) for k in ('external','perm','turn','dyadic')])
    print('Resource costs include the following checks. The prototype is for uninterrupted writes under exclusive access. Every successful arm must also return every canonical factor bit.\n')
    print(f"Data acquisition and checked ingestion took {f['fetch_s']:.2f} seconds including {f['fetch_factors_s']:.2f} for the adapter. The separate original-order and canonical-order comparison with exact interval checks took {f['audit_s']:.2f} seconds. Total measured time was {e['wall_s']:.2f} seconds. Peak RSS was {e['rss']:,} bytes, including the input conversions, libraries, tile workspace, verification and index arithmetic.\n")
    def timing(k):
        q=read(root/(k+'.json'))
        if 'rejected' in q:return
        for title in ['install','undo']:
            yield [k,title,f"{q['preparation_s'] if title=='install' else 0:.4f}"]+[
                f"{q[title][field+'_s']:.4f}" for field in ('pin','preflight','weights','factors','verification')]
    table(['Method','Move','Preparation','Starting check','Preflight','Model write','Factor write','Ending check'],
          [v for k in ('external','perm','turn','dyadic') for v in timing(k)])
    print('## Width of the inverse by layer and projection\n')
    print('Bits for an independent index in each matrix, rounded up. Pooling the exact cardinalities avoids intermediate rounding.\n')
    table(['Layer','Key','Output gate','Output','Query','Value'],(
        [i]+[g['per_site'][v['key']] for v in z[5*i:5*i+5]] for i in range(24)))
    print('## Multiplicity of each ambiguous cell\n')
    table(['Possible initial values','Cells'],g['aggregate'])
if __name__=='__main__':main()
