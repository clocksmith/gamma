"""Offline receipt consistency and byte accounting. No native or numerical imports."""
from pathlib import Path
import json,sys

def read(p):return json.loads(Path(p).read_bytes())
def require(v,message):
    if not v:raise ValueError(message)

STATES=[''.join(ch for i,ch in enumerate('HCVD') if mask>>i&1) for mask in range(16)]
SITES=('11','17','23')


def audit(path,host=None):
    grouped=read('../integer_bridge/grouped.json')['sites']
    raw=read('expected.json')
    prior=read('../integer_bridge/checked-mac.json')
    known=read('arm.json')
    current=read(path)
    steps=read('../narrow_merge/schedule.json')
    require(len(steps)==100 and steps[-1]=='' and set(steps)==set(STATES)
            and sum(x=='HCV' and y=='CV' for x,y in zip(steps,steps[1:]))==6,'coverage')
    require(current['path']==steps and current['factors']==prior['packets'],'inputs')
    require(current['inputs']==known['inputs'] and len(bytes.fromhex(current['inputs']))==32,'vectors')
    source=[grouped[s]['source'] for s in SITES]
    require(current['source']==source,'BF16')
    if host is not None:require((current['team'],current['width'])==host,'SIMD')
    records=[]
    for s in SITES:
        r=raw[s]
        g=grouped[s]
        require(r['source']==g['source'] and r['steps']==g['shifts'],'initial')
        require(len(r['records'])==72 and sum(r['span_counts'].values())==2304,'counts')
        require(sum(v['marked_rows'] for v in r['records'])==2304-r['span_counts']['6'],'tags')
        for row in r['records']:
            require(0<row['bits']<=row['capacity']<=16384 and row['capacity']%512==0 and
                    row['margin']==row['capacity']-row['bits'] and
                    0<=row['marked_rows']*512-row['bits']<512 and
                    -32768<=row['low']<=row['high']<=32767,'admission')
        require(sum(v['bits'] for v in r['records'])==g['index_bits'],'same fields')
        records.extend(r['records'])
        require(set(r['grid'])==set(r['raw'])==set(STATES),'all subsets')
        for k,h in r['grid'].items():
            require(h==g['targets'][k]['grid'] and len(bytes.fromhex(r['raw'][k]))==32,'reference')
    a=current['modes']['marked']
    b=current['modes']['index']
    prior_index=prior['modes']['side']
    require(a['descriptor']==b['exponents']==6912 and a['external']==0,'directory')
    require(b['external']==sum((r['bits']+7)//8 for r in records) and
            b['offset']==4*(len(records)+1),'index')
    require(a['flag_scratch']==64 and a['entry_exit_tile']==4100 and
            a['registration_tile']==262152 and a['row_steps']==32,'temporary')
    for name,t in current['modes'].items():
        require(t['verified']==102 and t['steps']==100 and t['final']==source and t['merkle']==7040 and
                t['payload']==42467328 and t['factors']==1032192 and t['bounds_ns']>0,'row')
        roots=t['roots']
        require(set(roots)==set(map(str,range(-1,16))) and len(set(roots.values()))==17 and
                all(len(bytes.fromhex(d))==128 for d in roots.values()),'all roots')
        require(roots==known['modes'][name]['roots'],'cross-machine roots')
        require(set(t['products'])==set(STATES),'all products')
    require(b['roots']==prior_index['roots'],'historical index')
    require(a['products']==b['products'],'different answers')
    for pairs in a['products'].values():
        require(len(pairs)==3 and all(len(p)==2 and all(len(bytes.fromhex(v))==32 for v in p) for p in pairs),
                'products')
    return dict(team=current['team'],width=current['width'],rows=6912,blocks=len(records),
            capacity=sum(r['capacity'] for r in records),bits=sum(r['bits'] for r in records),
            min_spare=min(r['margin'] for r in records),marked_rows=sum(r['marked_rows'] for r in records),
            can_cross_zero=sum(r['crossings'] for r in records),released=b['external']+b['offset'],
            all_grid_hashes=len(STATES)*len(SITES),matched_products=len(STATES)*len(SITES)*2,
            original_words=a['payload']//2,marked_setup_ns=a['bounds_ns'],index_setup_ns=b['bounds_ns'])


if __name__=='__main__':
    print(json.dumps(audit(*sys.argv[1:]),sort_keys=True,indent=1))
