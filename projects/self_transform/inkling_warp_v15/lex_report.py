"""Verify the three dictionary trials and tally paired complete calls without raw features."""
from itertools import product
import json
import sys
from desks import DESKS,METHODS
from desk_report import verified
from desk_full import alternatives
from recount import RAW,read,require

RULES=('native','shuffled','generated')


def check(label):
    log=list(map(json.loads,(RAW/(label+'.jsonl')).read_text().splitlines()))
    start,*events,finish=log
    require(start['event']=='source' and start['threads']==6 and finish['event']=='complete' and
            finish['seconds']<1500 and finish['peak']<12*2**20,'conditions')
    require(start['head']=='b79c4faf549b42e7e9a0f7e8b1777fbd5a3e422b9f9de969db302db7030cd115' and
            start['program']==read(RAW/'ranges.json')[1]['sha'] and
            start['fit']=='fa2a8c42699c1004843c1e72e67996934a01fb5487929aa216f3a0112e9965c4' and
            start['task']=='f60b72e828765eb5387ce58b9edab72c378d8c8dffbd0507d22774ed13735f71','files')
    offers=[]
    totals={}
    for rule in RULES:
        group,events=events[:9],events[9:]
        x,z,*items,y=group
        require(x['event']=='dictionary' and z['event']=='compiled' and y['event']=='rebuilt' and
                x['sha']==y['sha'] and all(e['rule']==rule for e in group),'order')
        for d,e in zip(DESKS,items,strict=True):
            require(e['event']=='offer' and e['desk']==d and len(e['packet'])==len(e['decoded'])==64 and
                    0<e['size']<=16384 and 0<e['size_map'] and
                    (e['size'],e['size_map'])==totals.setdefault(d,(e['size'],e['size_map'])),'matched')
            offers.append(e)
    require(not events and sum(e['size'] for e in offers)==finish['size'],'total')
    return offers


def report(label):
    offers=check(label)
    grades=read(RAW/(label+'.scores.json'))
    d,m=alternatives(verified('desk01',[a+'_'+b for a,b in product(DESKS,METHODS)])[1])
    full={r[0] for r in read(RAW/'ranges.json')[1]['rows'] if r[1] and r[2]}
    near=set.intersection(*m['near'])
    sign={u for q in read(RAW/'taps.json') if q['rule']=='response' for u,a,b,h in q['grades'] if a and b}
    require(len(full)==60 and len(near)==59 and len(sign)==57,'references')
    variants={}
    for row,(packet,data) in zip(offers,grades,strict=True):
        r,desk=row['rule'],row['desk']
        require(packet==row['packet'] and {z[0] for z in data}=={k for k,h in d.items() if h==desk} and
                len(data)==4*len(DESKS[desk].split()),'covered')
        a,b=variants.setdefault(r,(set(),set()))
        for key,act,fld,out in data:
            require(act in (0,1) and fld in (0,1) and len(out)==64,'case')
            if act:a.add(key)
            if fld:b.add(key)
    print('# Using the language model vocabulary as a dictionary')
    print('\n| Basis | Actions | Fields | Complete | '+' | '.join(DESKS)+' |')
    print('|---|---:|---:|---:|'+'---:|'*6)
    wins={}
    for r,(a,b) in variants.items():
        wins[r]=a&b
        print('|',r,'|',len(a),'|',len(b),'|',len(a&b),'|',
              ' | '.join(str(sum(d[k]==desk for k in a&b)) for desk in DESKS),'|')
    hit=wins['native']
    print('\n| Native vs | Fixed | Broke | Net |')
    print('|---|---:|---:|---:|')
    for n,ctrl in (('shuffled',wins['shuffled']),('generated',wins['generated']),('signed',sign),('full',full),('retrieval',near)):
        print(f'| {n} | {len(hit-ctrl)} | {len(ctrl-hit)} | {len(hit)-len(ctrl)} |')
    print('\n| Desk | Packet B | Expanded maps B |')
    print('|---|---:|---:|')
    for x in offers[:6]:print(f"| {x['desk']} | {x['size']:,} | {x['size_map']:,} |")
    print('\n| Basis | Fit field error % | Fit action error % | Compilation s |')
    print('|---|---:|---:|---:|')
    for r in map(json.loads,(RAW/(label+'.jsonl')).read_text().splitlines()):
        if r['event']=='dictionary':start=r['seconds']
        if r['event']=='compiled':
            f,a=r['fields'],r['actions']
            print(f"| {r['rule']} | {100*f[0]/f[1]:.3f} | {100*a[0]/a[1]:.3f} | {r['seconds']-start:.2f} |")
    print('\nKeep the native basis.' if len(hit)>=max(60,len(wins['generated'])+4,len(wins['shuffled'])+4)
          else '\nClose native vocabulary matching under this rule.')


if __name__=='__main__':
    report(sys.argv[1])
