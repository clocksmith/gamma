"""Numeric bridge between the two exact checks and the revised manuscript."""
import json
from pathlib import Path

def values():
    data=Path('../inkling_warp_v11')
    def get(folder,name):
        return json.loads((data/folder/(name+'.json')).read_text())
    rp=get('decision_rank','recomputed')
    rank=get('decision_rank','lower')
    m=get('decision_rank','upper')
    n=rp['checked_training_rows']
    q=rp['disjoint_triples']
    assert n==512 and m['rank']==n and rp['required_real_rank']==2
    assert m['determinant_mod_prime']==rp['determinant_mod_65521']>0
    assert rank['scores_digest']==rp['all_original_scores']
    assert len(rank['triples'])==q and rp['rank_one_max_correct']==n-q
    assert len({j for t in rank['triples'] for j in t['rows']})==3*q
    for t in rank['triples']:
        for i,v in enumerate(t['scores']):
            assert all(v[j]>v[i] for j in range(3) if j!=i)
    fit=get('finite_rank','verdict')
    assert get('finite_rank','meta')['source']==rank['source']==m['source']
    out=dict(rkTriples=q,rkBound=n-q,rkDet=f"{m['determinant_mod_prime']:,}",rkConst=fit['c'])
    def correct(cell):
        pred=cell['predictions']
        labels=get('bithead','panel')['fit']
        assert len(pred)==n
        assert cell['correct']==sum(label==winner for (_,label,_),winner in zip(labels,pred,strict=True))
        return cell['correct']
    for name,item in fit['arms'].items():
        for mode in ('raw','cap'):
            cell=item[mode]
            out['rk'+name+mode]=correct(cell)
            out['rk'+name+mode+'ties']=len(cell['ties'])
        out['rk'+name+'lost']=item['cap']['tie_losses']
        out['rk'+name+'bytes']=f"{item['bytes']:,}"
    assert fit['pass_joint']==all(fit['gates'])
    rs=get('lanes','verdict')
    for name,alias in [('lanes','Inside'),('compact','Pack'),('external','Outside')]:
        entry=rs['statistics'][name]
        assert entry['all_ns']['n']==100 and entry['peel_ns']['n']==10
        out['lane'+alias+'Reads']=entry['verified_readouts']
        for field,short in [('all_ns','All'),('install_ns','Install'),('remove_ns','Remove'),('peel_ns','Peel')]:
            for point,tag in [('median','Med'),('maximum','Max')]:
                out['lane'+alias+short+tag]=f"{entry[field][point]/1e6:.4f}"
        for arm in ['A','B','C']:
            out['lane'+alias+arm]=f"{entry['decode_ns'][arm]['median']/1e6:.4f}"
    return out
