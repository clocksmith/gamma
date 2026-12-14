"""Offline accounting and immutable-state checks. No model, native runtime or NumPy."""
import hashlib,json,math,sys
from pathlib import Path

LAYERS=('11','17','23')
KEYS='HCVD'
SETS=[''.join(x for j,x in enumerate(KEYS) if n&(1<<j)) for n in range(16)]


def load(p):return json.loads(Path(p).read_bytes())
def check(ok,msg):
    if not ok:raise AssertionError(msg)
def hashstr(s,n=32):return len(bytes.fromhex(s))==n


def audit(file='checked-mac.json'):
    grouped=load('grouped.json')
    sites=grouped['sites']
    base=load('../narrow_merge/direct.json')
    target=load('../float_merge/measured.json')['states']
    result=load(file)
    refs={}
    for line in Path('../float_merge/PLAN.md').read_text().splitlines():
        row=[v.strip() for v in line.split('|')]
        if len(row)==5 and row[1] in list(KEYS):
            refs[row[1]]=row[3]
            check(hashlib.sha256((Path('..')/row[2]).read_bytes()).hexdigest()==row[3],'packet digest')
    check(result['packets']==[refs[k] for k in KEYS],'factors')
    check([r['e'] for r in grouped['alphabet']]==list(range(-30,-7)) and
          all(r['maxbits']==15 and hashstr(r['fields']) for r in grouped['alphabet']),'alphabet')
    check(result['source']==[sites[q]['source'] for q in LAYERS]==[base['roots'][q] for q in LAYERS],'source')
    schedule=load('../narrow_merge/schedule.json')
    check(result['path']==schedule and len(schedule)==100 and set(schedule)==set(SETS) and
          schedule.count('')==10 and schedule[-1]=='','path')
    check(sum(a=='HCV' and b=='CV' for a,b in zip(schedule,schedule[1:]))==6,'peel')
    for name in LAYERS:
        s=sites[name]
        check(sum(s['histogram'].values())==2304 and s['min_margin']>=0 and
              s['max_bits']<=32768 and 0<s['changed']<=s['index_bits'] and
              s['low']>=-32768 and s['high']<=32767,'capacity and range')
        for mask in SETS[1:]:
            r=s['targets'][mask]
            check(r['target']==target[mask][name]['hashes']['ordinary'] and
                  r['half']==base['sites'][name][mask]['fp16']['ordinary'],'floating controls')
        for typ in ['grid','carried']:
            check(len({s['targets'][mask][typ] for mask in SETS})==16,'distinct destinations')
    total={k:sum(r[k] for r in sites.values()) for k in ('changed','index_bits','lost')}
    ratios={}
    for mask in SETS[1:]:
        norms=[v['norms'][mask] for v in sites.values()]
        denom=math.fsum(v['signal'] for v in norms)
        row={k:math.sqrt(math.fsum(v[k] for v in norms)/denom) for k in ('grid','carried','half')}
        check(all(math.isfinite(x) and x>0 for x in row.values()),'norms')
        ratios[mask]=row
    modes=result['modes']
    check(set(modes)=={'inside','plain','side'},'modes')
    for name,r in modes.items():
        check(r['checked']==(101 if name=='plain' else 102) and r['moves']==100 and
              r['final_bf16']==(name!='plain'),'endpoints')
        check(r['factors']==4*3*21504*4 and r['exponents']==6912 and r['payload']==42467328 and
              r['merkle']==216*32+128,'arrays')
        if name=='side':
            check(0<=8*r['external']-total['index_bits']<=7*216 and r['offset']==217*4,'side')
        else:check(r['external']==r['offset']==0,'no external bytes')
        reg=r['roots']
        check(set(map(int,reg.keys()))==set(range(-1,16)) and len({v[:192] for v in reg.values()})==17 and
              all(hashstr(v,128) for v in reg.values()),'registered roots')
        check(len({reg[str(i)][192:] for i in range(16)})==1,'constant metadata in integer mode')
        for key,stamp in reg.items():
            if name=='side':check(stamp[:192]==modes['plain']['roots'][key][:192],'unmodified integers')
            if name=='inside':
                check(stamp[192:]==modes['plain']['roots'][key][192:],'same scales')
                check((key=='-1')==(stamp[:192]==modes['plain']['roots'][key][:192]),'carrier effect')
        check((reg['-1'][192:]!=reg['0'][192:])==(name=='side'),'cleared stream')
    return dict(**total,relative=ratios,min_margin=min(x['min_margin'] for x in sites.values()),
         max_bits=max(x['max_bits'] for x in sites.values()),peels=6,steps_per_arm=100,bf16=['inside','side'],
         smaller_than_half=sum(t['carried']<t['half'] for t in ratios.values()),
         all_under_five_percent=all(t['carried']<=.05 for t in ratios.values()))


if __name__=='__main__':
    print(json.dumps(audit(*sys.argv[1:]),indent=1,sort_keys=True,allow_nan=False))
