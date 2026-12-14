"""Compute the charged comparison from the same 300 resident model calls."""
from pathlib import Path
import json
from statistics import median

def resident_values():
    p=Path('../inkling_warp_v11/resident/receipts')
    v=json.loads((p/'verdict.json').read_bytes())
    pins=json.loads((p/'pins.json').read_bytes())
    half=json.loads((p/'half.json').read_bytes())
    cases=[json.loads(line) for line in (p/'trace.jsonl').read_text().splitlines()]
    assert not v['stream_pass'] and not v['latency_pass']
    same=lambda x:len(set(x))==1
    arms=[]
    medians=[]
    signs=[]
    audited=[]
    nbytes={e['bytes'] for e in pins['packets'].values()}
    assert nbytes=={43104} and len(pins['packets'])==3
    for k,label,factors in [('float','Floating branch',2*(3072+2304)*4*4),
                            ('packed','Byte branch',43104),('merged','In place',43104)]:
        calls=sorted((a for a in cases if a['event']=='call' and a['arm']==k),key=lambda a:a['index'])
        assert [a['index'] for a in calls]==list(range(100))
        signs.append([(r['uid'],r['margin']>0) for r in calls])
        s=v['statistics'][k]
        assert (s['task']['correct'],s['clean']['correct'],s['active']['correct'],s['tokens'])==(40,10,5,9510)
        times=[r['charged_ns'] for r in calls]
        assert median(times)==s['timer']['charged_ns']['median']
        total=s['total']['end_to_end']['total']
        audited.append((total+sum(r['switch_ns']-r['charged_ns'] for r in calls))/1e9)
        medians.append(f'{median(times)/1e6:.3f}')
        arms.append(f"{label} & {factors:,} & {median(times)/1e6:.3f} & {max(times)/1e6:.3f} & {total/1e9:.3f} "+r"\\")
    assert signs[0]==signs[1]==signs[2]
    assert sum(r['origin']=='ABC' and r['dest']=='BC' for r in calls)==10
    assert all(r['sha']==pins['states'][r['dest']]['sha'] for r in calls)
    drift=v['half']['naive']['different']
    assert len(drift)==10 and same(drift) and v['half']['backup']['matches']==100
    assert half['backup_bytes']==2*2*3072*2304
    parts=[median([r[k+'_ns'] for r in calls])/1e6 for k in ('pre','write','audit')]
    assert max(audited)-min(audited)<.01*min(audited)
    return dict(midFloat=medians[0],midByte=medians[1],midPlace=medians[2],
                residentAudited=', '.join(f'{t:.3f}' for t in audited),residentRows='\n'.join(arms),residentFast=str(sum(t<20000000 for t in times)),
                residentHalf=f'{drift[0]:,}',residentParts=', '.join(f'{t:.2f}' for t in parts),
                residentMath=f"{v['statistics']['float']['total']['branch']['total']/1e6:.1f}")
