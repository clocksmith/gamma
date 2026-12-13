"""Read-only cross-checks for the promoted half-precision projection."""
from pathlib import Path
import json,math

def native_values():
    here=Path('../inkling_warp_v11/native')
    def read(name):return json.loads((here/(name+'.json')).read_text())
    def index(rows):
        d={(r['site'],r['task']):r for r in rows}
        assert len(d)==len(rows)==9
        return d
    independent=read('counts')
    exhaustive=read('exhaustive')
    assert exhaustive['digest']==independent['final']['sha256']==read('second')['bytes']
    assert independent['original']['ties']==read('first')['bad_adjacencies']
    assert independent['final']['ties']==independent['final']['descents']==0
    assert independent['alphabet']['source_words']==8704
    observed=read('observed')
    data=index(observed['rows'])
    second=index(read('matrix_replay'))
    cost=index(read('side')['rows'])
    assert observed['site_bytes']==14155776
    rows=[]
    for layer in (11,17,23):
        part=[(layer,t) for t in ('intake','appeal','release')]
        for i in part:
            assert data[i]['fp16_sha']==data[i]['restored_sha']==second[i]['fp16_sha']==cost[i]['before']==cost[i]['after']
            assert data[i]['installed_sha']==second[i]['installed_sha']
            assert int(data[i]['values'][9])==second[i]['ordinary_drift']==cost[i]['raw_errors']
            assert abs(second[i]['relative_error']-data[i]['relative_error']['map'])<1e-10
        worst=[max(100*data[i]['relative_error'][key] for i in part) for key in ('naive','map')]
        drift,snap=(sum(cost[i][k] for i in part) for k in ('raw_errors','snap_errors'))
        bits=[cost[i]['bits'] for i in part]
        rows.append(f'{layer} & {worst[0]:.4f} & {worst[1]:.4f} & {drift:,} & {snap} & {min(bits)}--{max(bits)}'+r' \\')
    assert max(r['relative_error']['map'] for r in data.values())<=.10
    payload=[r['aux_bytes'] for r in cost.values()]
    return dict(nativeRows='\n'.join(rows),nativeAlphabet=f"{independent['alphabet']['source_words']:,}",
                nativeTies=f"{independent['original']['ties']:,}",
                nativePairs=f"{read('second')['total_with_negative_mirrors']:,}",
                nativeMin=min(payload),nativeMax=max(payload),
                nativeTotal=f"{sum(r['raw_errors'] for r in cost.values()):,}",
                nativeSnap=sum(r['snap_errors'] for r in cost.values()),
                nativeDiffer=f"{sum(int(r['values'][11]) for r in data.values()):,}",
                nativeApplications=f"{sum(int(r['values'][0]) for r in data.values()):,}")
