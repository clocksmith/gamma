"""Check the arithmetic gates without the owner, reference builder, packets or labels."""
import math,json,hashlib
from pathlib import Path

DIR=Path(__file__).resolve().parent
TAGS='HMPT'
MASKS=[''.join(x for i,x in enumerate(TAGS) if m>>i&1) for m in range(16)]
SITES=('11','17','23')


def load(p):return json.loads(Path(p).read_bytes())


def need(b,msg):
    if not b:raise ValueError(msg)


def validate(ref):
    old=load(DIR/'../integer_bridge/grouped.json')['sites']
    fixture=ref['fixture']
    if fixture:
        data=load(DIR/'../two_byte/menu-apple.json')['trials'][1]['cost']
        need(ref['packets']=={k:v['sha'] for k,v in data['files'].items()} and ref['decoded']==data['digest'],'fixture')
    else:
        need(ref['packets']==load(DIR/'../two_byte/fit-pins.json'),'training pins')
    sites=ref['sites']
    need(set(sites)==set(SITES) and len(bytes.fromhex(ref['decoded']))==32,'layout')
    for k,r in sites.items():
        need(r['targets']['']==old[k]['targets'][''] and
             all(r[x]==old[k][x] for x in ('source','shifts','block_ledger','index_bits','min_margin')),'original rows')
        need(-32768<=r['low']<0<r['high']<=32767,'overflow')
        need(set(r['targets'])==set(r['norms'])==set(MASKS),'sets')
        for field in ('target','grid','carried','half'):
            need(len({bytes.fromhex(z[field]) for z in r['targets'].values()})==16,'unique images')
        if fixture:
            for m,out in r['targets'].items():
                if 'H' not in m:
                    earlier=m.translate(str.maketrans(TAGS,'HCVD'))
                    need(out==old[k]['targets'][earlier],'preserved fixture')
    need(set(ref['relative'])==set(MASKS[1:]),'targets')
    for mask in MASKS[1:]:
        def n(key):return math.fsum(t['norms'][mask][key] for t in sites.values())
        need(n('signal')>0,'empty movement')
        for kind in ('half','grid','carried'):
            x=math.sqrt(n(kind)/n('signal'))
            need(math.isfinite(x) and math.isclose(x,ref['relative'][mask][kind],rel_tol=1.e-12),'movement')
    worst=max(x['carried'] for x in ref['relative'].values())
    need((worst<=.05)==ref['eligible'],'decision')
    return dict(eligible=ref['eligible'],fixture=fixture,worst=worst)


if __name__=='__main__':
    import sys
    for x in sys.argv[1:]:print(validate(load(x)))
