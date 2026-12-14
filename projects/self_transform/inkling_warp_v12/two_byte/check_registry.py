"""A narrow runtime smoke test using the four old rank-four factors, then one rank one."""
import hashlib,json,sys,time
from pathlib import Path
import numpy as np
from product import require,sha,SITES
import registry as reg,packets

HERE=Path(__file__).resolve().parent


def files():
    records={}
    for text in (HERE/'../float_merge/PLAN.md').read_text().splitlines():
        parts=[p.strip() for p in text.split('|')]
        if len(parts)==5 and parts[1] in ('H','C','V','D'):
            records[parts[1]]=(HERE/'..'/parts[2],parts[3])
    return {tag:records[k] for tag,k in zip(reg.LETTERS,'HCVD',strict=True)}


def trial():
    original=json.loads((HERE/'../narrow_merge/direct.json').read_bytes())
    common=files()
    w=np.empty((3,2304,3072),'<u2')
    require(sys.stdin.buffer.readinto(w)==w.nbytes and not sys.stdin.buffer.read(1),'input')
    initial=reg.flat(w)
    api=reg.reader()
    reports=[]
    for small in (False,True):
        if small:common['H']=(HERE/'../generation/functions-run/q2.bin',packets.Q2)
        f,programs,cost=packets.unpack(common,legacy=True)
        regs,stats=reg.load_both(w,f)
        compared=0
        fields={}
        for mode,entry in regs.items():
            for name,meta in entry.registered.items():
                if not name or (small and 'H' in name):continue
                ref=name.translate(str.maketrans(reg.LETTERS,'HCVD'))
                needed=[original['sites'][str(i)][ref]['fp16'] for i in SITES]
                tag='encoded' if mode=='embedded' else 'ordinary'
                require(meta['flat']==[record[tag] for record in needed],'reference words')
                require(stats['nearest_bf16_misses'][name]==sum(z['source_fail'] for z in needed),'round-trip rate')
                if mode=='index':
                    require(sum(meta['bits'])==sum(z['idx_bits'] for z in needed),'index')
                compared+=3
            for key in ('H','HM','HMP','MP','MT','HMPT','T',''):entry.switch(key)
            entry.close()
            require(reg.flat(w)==initial,'finish')
            fields[mode]=dict(root=entry.registered['H']['flat'],bits=entry.report()['peak_used_bits'],
                       minimum_margin=min(min(v['margin']) for k,v in entry.registered.items() if k),
                       placements={k:v['root'] for k,v in entry.registered.items()})
        require(compared==(42 if small else 90),'reference coverage')
        reports.append(dict(cost=cost,rank_one=small,compared=compared,fields=fields,
                            misses=stats['nearest_bf16_misses']))
        del regs,entry,f,programs
    require(reports[0]['fields']['embedded']['root']!=reports[1]['fields']['embedded']['root'],'substitution')
    return dict(base=initial,restored=reg.flat(w),trials=reports,scope='mechanical only')


if __name__=='__main__':print(json.dumps(trial(),sort_keys=True,indent=1))
