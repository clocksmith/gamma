"""Independent recount of shifted internal responses, equal-rate controls and paired ablations."""
from pathlib import Path
import json,math,statistics

def response_values():
    folder=Path('../inkling_warp_v11/phase_response')
    records=folder/'measured'
    def get(name):return json.loads((records/name).read_text())
    first=(11,17,23)
    other=(5,12,15,21)
    methods=('four8','byte4','geometric','response','diagonal','permute','hadamard','phase','twist','sine')
    challengers=methods[-3:]
    index=range(1,10)
    gm=statistics.geometric_mean
    data={}
    inverses=0
    for s in first+other:
        for i in index:
            f,t=[get(f'{path}/{s}/{i:02d}.json') for path in ('fit','transfer')]
            assert f['input_sha']!=t['input_sha'] and f['factor_sha']==t['factor_sha']
            assert set(methods)==f['arms'].keys()==t['arms'].keys()
            for a in methods:
                x,y=[row['arms'][a] for row in (f,t)]
                assert x['packet_bytes']==y['packet_bytes']==21760
                assert x['packet_sha']==y['packet_sha']
                assert x['apply']['sha']==y['apply']['sha']!=t['initial']
                assert x['undo']['sha']==y['undo']['sha']==f['initial']==t['initial']
                inverses+=2
            data[i,s]=(f,t)
    def err(group,op,kind='response'):
        num=den=0.
        for v in group:
            if kind=='weight':
                num+=v['arms'][op]['apply']['sse'] if op!='direct' else v['direct_sse']
                den+=v['ss']
            else:
                num+=sum(v['arms'][op]['apply']['errors'] if op!='direct' else v['direct_errors'])
                den+=sum(v['energy'])
        return math.sqrt(num/den)
    chosen=min(challengers,key=lambda a:gm(err([data[i,s][0]],a) for i in index for s in first))
    assert chosen==get('selection.json')['winner']=='twist'
    rows=[]
    values={}
    for a,name in zip((*methods,'direct'),('Four bits, rank eight','Eight bits, rank four','Weight fit, phase codes',
                'Response fit, no head map','Diagonal rescaling','Signed permutation','Signed Hadamard',
                'Unit phase','Phase by radius','Sine shears','Full factors, direct merge'),strict=True):
        results=[]
        for idx,metric in ((0,'response'),(1,'response'),(1,'weight')):
            z=[err([data[i,s][idx] for s in other],a,metric) for i in index]
            results.append(f'{100*gm(z):.3f}')
            for j,x in zip(index,z,strict=True):values[j,a,idx,metric]=x
        rows.append(name+' & '+' & '.join(results)+r'\\')
    grouped={}
    def resp(j,a):return values[j,a,1,'response']
    for j in index:
        ctrl=min(methods[:-3],key=lambda a:resp(j,a))
        pub=data[j,5][1]['repo'].split('/')[0]
        grouped.setdefault(pub,[]).append(resp(j,chosen)/resp(j,ctrl))
    rr=[gm(g) for g in grouped.values()]
    assert len(rr)==7 and inverses==1260
    return dict(respRows='\n'.join(rows),respAll=inverses,respGroups=sum(x<1 for x in rr),
                respExcess=f'{100*(gm(rr)-1):.1f}',
                respAll4=sum(resp(j,chosen)<resp(j,'four8') for j in index),
                respNoMap=sum(resp(j,'response')<resp(j,chosen) for j in index),
                respShape=format(sum(f['fit'][chosen]['changed_shapes'] for f,t in data.values()),","),
                respBlocks=format(sum(f['fit'][chosen]['blocks'] for f,t in data.values()),","))
