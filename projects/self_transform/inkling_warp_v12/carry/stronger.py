"""Pool prior control measurements with the rendering-only controls."""
import math,json
from pathlib import Path
from audit_carry import audit,need,SITES


def compare():
    study=audit()
    estimates=json.loads(Path('controls.json').read_text())
    need(estimates['scalar']==[32768]*3)
    heading=['7','3','1','site','band','unit','map','tags']
    out={}
    for menu,ref in study['scores'].items():
        raw=estimates['tests'][menu]
        vals=raw['sites']
        summary={}
        for option in heading:
            parts=[vals[key][option] for key in SITES]
            refused=sum(p.get('misses',0) for p in parts)
            if refused:
                need(option in ('7','3'))
                summary[option]=dict(blocked=refused)
                continue
            error=math.fsum(p['error'] for p in parts)
            row=dict(relative=math.sqrt(error/ref['energy']),maximum=max(p['maximum'] for p in parts),
                     zero=sum(p['zero'] for p in parts),
                     cross=(sum(p['crossed'] for p in parts)+raw['other_signs']) if menu=='learned' else None)
            if option in ('site','band','unit'):
                row['assigned']=[sum(p['allocation'][k] for p in parts) for k in range(3)]
            if option=='map':
                n=row['lowered']=sum(p['lowered'] for p in parts)
                row['extra_address_and_one_bit']=3*n+(n+7)//8
            summary[option]=row
        for k,match in [('1','direct1'),('tags','tags')]:
            need(math.isclose(summary[k]['relative'],ref['results'][match]['relative'],rel_tol=1e-9))
        need(summary['unit']['relative']<=summary['band']['relative']+1e-15<=summary['site']['relative']+2e-15)
        out[menu]=summary
    print('# Rendering and width selection\n')
    print('Pooled relative error in percent. Every control shows the actual fine tick while edited. The site, band and group comparators optimize constant width with oracle access to all 15 numerical targets. Map uses the same schedule of reductions as the live method with no requirement that a value identify its width. These controls are reference calculations. Only Tags was installed in this study.\n')
    print('| Menu | Seven | Three | One | Site | Band | Group | Map | Tags |')
    print('|---|---:|---:|---:|---:|---:|---:|---:|---:|')
    for name,record in out.items():
        print('|',name,'|',' | '.join('refused' if 'blocked' in r else f"{r['relative']*100:.8f}" for r in record.values()),'|')
    print('\nThe next table gives the worst absolute error in weight units on any admitted whole menu. Refused means at least one coordinate at one required intermediate boundary failed. The unit for a band straddles neighboring triplets to close both pairing orders.\n')
    print('| Menu | Seven | Three | One | Site | Band | Group | Map | Tags |')
    print('|---|---:|---:|---:|---:|---:|---:|---:|---:|')
    for name,record in out.items():
        print('|',name,'|',' | '.join('refused' if 'blocked' in r else f"{r['maximum']:.6g}" for r in record.values()),'|')
    print('\n## Separately identified precision\n')
    print('| Menu | Widths reduced in Map | Extra bytes with positions and one bit | Oracle bands choosing 7 / 3 / 1 | Oracle groups choosing 7 / 3 / 1 |')
    print('|---|---:|---:|---:|---:|')
    for name,record in out.items():
        label=record['map']
        print('|',name,'|',label['lowered'],'|',label['extra_address_and_one_bit'],'|',
              ' / '.join(map(str,record['band']['assigned'])),'|',' / '.join(map(str,record['unit']['assigned'])),'|')
    print('\nMap defaults to seven. Listed addresses use three bytes each plus a packed bit distinguishing one from three. This excludes count, alignment, search structure and any index. Other coding or recomputation can change that cost. Oracle allocations include only groups or bands containing actual off-grid words.\n')
    print('## All 15 learned stacks\n')
    print('| Method | Word changes against a requested zero movement | Changes of sign bit |')
    print('|---|---:|---:|')
    for key,score in out['learned'].items():
        print(f"| {key} | {score['zero']:,} | {score['cross']:,} |")
    print('\nThese counts repeat addresses across outputs. A sign change includes moves requested by the program. It is not by itself an error.')


if __name__=='__main__':compare()
