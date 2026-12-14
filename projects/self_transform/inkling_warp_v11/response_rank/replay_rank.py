"""Recreate the exact inequalities without model weights or activations. No PyTorch required."""
import json,math,sys
from pathlib import Path
from fractions import Fraction as F
from proof_int import group,require,witness
from propose import float_block,rationalize

def read(path):return json.loads(Path(path).read_bytes())

def replay(sites,arm,rounded,old):
    blocks,thresholds=group(sites,arm,rounded)
    matrices=[float_block(z,thresholds) for z in blocks]
    proofs=[]
    values=[F(*p['alpha']) for p in old['proofs']]
    require(F(0) in values and F(1) in values and len(values)==len(set(values)),'support directions')
    for alpha in values:
        # Exact integer checks on locally regenerated proposals. Only the certified
        # inequalities, not the last digits of approximate eigenvalues, matter.
        est=[rationalize(d,alpha) for d in matrices]
        proofs.append(witness(blocks,thresholds,alpha,est))
    lo=max(t['lower'] for t in proofs)
    hi=min([sum(len(z[0]) for z in blocks)]+[z['feasible']['rank'] for z in proofs if z['feasible']])
    require(lo<=hi and lo>=old['lower'] and hi<=old['upper'],'failed to reestablish interval')
    require(old['fixed']==(old['lower']==old['upper']) and
            old['excludes_32']==(old['lower']>32) and old['achieves_32']==(old['upper']<=32),
            'verdict mismatch')
    for dim,tag in ((0,'response'),(1,'weight')):
        test=next(p for p in proofs if p['alpha']==[dim,1])
        require(test['lower']>=old['one_axis'][tag],'single-criterion lower bound')
    return [old['lower'],old['upper']]

def verify(folder,prior):
    choice=read(prior/'verdict.json')
    winner=choice['selection']['winner']
    releases=choice['primary']['releases']
    require(len(releases)==9 and [x['index'] for x in releases]==list(range(1,10)),'selection')
    records=[]
    for j,release in enumerate(releases,1):
        best=release['control']
        result=read(folder/f'{j:02d}-bounds.json')
        require((winner,best)==(result['winner'],result['control']),'changed comparator')
        sites=[]
        for s in (5,12,15,21):
            measurement=read(prior/'measured'/'transfer'/str(s)/f'{j:02d}.json')
            x=read(folder/f'{j:02d}-{s}.json')
            require((x['index'],x['site'])==(j,s) and set(x['methods'])=={best,winner} and
                    x['model_sha']==measurement['source']['model']['sha256'] and
                    all(x[k]==measurement[k] for k in ('input_sha','factor_sha')),'wrong input')
            def same(pair,values):
                for z,k,v in zip(pair,x['bits'],values,strict=True):
                    require(type(z) is int and z>0 and math.isclose(z/(1<<k),v,rel_tol=1.e-9),'measurement')
            same(x['norms'],[measurement['ss'],sum(measurement['energy'])])
            for arm,rec in x['methods'].items():
                before=measurement['arms'][arm]
                require((rec['packet'],rec['edited'])==(before['packet_sha'],before['apply']['sha']),'deployment')
                same(rec['exact'],[before['apply']['sse'],sum(before['apply']['errors'])])
            sites.append(x)
        row=dict(index=j,repo=release['repo'],comparison=best)
        for kind,arm in [('selected',winner),('control',best)]:
            z=result['result'][arm]
            bounds=replay(sites,arm,False,z['real'])
            rel=replay(sites,arm,True,z['rounding_relaxation'])
            require(rel[0]<=bounds[1],'rounding relaxation inconsistent')
            row[kind]=dict(real=bounds,required_if_rounded=rel[0],
                           response_only=z['real']['one_axis']['response'],
                           weight_only=z['real']['one_axis']['weight'])
        records.append(row)
    return dict(choice=winner,records=records,summary={
        name:dict(minimum_known=sum(z[name]['real'][0]==z[name]['real'][1] for z in records),
                  excludes_32=sum(z[name]['real'][0]>32 for z in records),
                  feasible_32=sum(z[name]['real'][1]<=32 for z in records),
                  excludes_32_rounded=sum(z[name]['required_if_rounded']>32 for z in records))
        for name in ('selected','control')})

if __name__=='__main__':print(json.dumps(verify(Path(sys.argv[1]),Path(sys.argv[2])),indent=2))
