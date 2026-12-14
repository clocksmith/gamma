"""Derive the readout comparisons again from class labels and individual decisions."""
import json, math
from pathlib import Path

def readout_values():
    src=Path('../inkling_warp_v11')
    base=src/'bithead'
    new=src/'route'
    def doc(p):
        return json.loads(p.read_text())
    tasks=doc(base/'panel.json')['assess']
    first=doc(base/'audit.json')
    later=doc(new/'audit.json')
    scores=doc(new/'verdict.json')
    costs=doc(base/'runs/timings.json')
    responses={}
    for d in (base,new):
        for line in (d/'runs/predictions.jsonl').read_text().splitlines():
            row=json.loads(line)
            arm=row['arm']
            assert arm not in responses and row['indices']==[x for x,_,_ in tasks]
            responses[arm]=[answer==label for (_,label,_),answer in zip(tasks,row['predicted'],strict=True)]
    assert len(responses)==27 and len(tasks)==1024
    assert costs['four15']['payload_bytes']==17944 and costs['BF01']['payload_bytes']==18496
    assert set(scores['controls'])=={'adam4','rr4','warm4','adam8','rr8','warm8','half4','byte8'}
    assert scores['scope']=='development_only' and scores['holm_family_size']==16
    out={}
    for name,correct in responses.items():
        assert sum(correct)==scores['arms'][name]['correct']
        out['read'+name]=sum(correct)
    for key,obj,start,finish in (('BF01',first,'transitions','elapsed_ns'),('FQ01',later,'switches','total_ns')):
        tab=scores['comparisons'][key]
        targets=scores['controls']
        for k in tab:
            up=sum(a and not b for a,b in zip(responses[key],responses[k],strict=True))
            lost=sum(b and not a for a,b in zip(responses[key],responses[k],strict=True))
            assert (up,lost)==(tab[k]['corrected'],tab[k]['broken'])
        minimum=min(tab[k]['accuracy_difference_pp'] for k in targets)
        worst=max(tab[k]['holm_adjusted_p'] for k in targets)
        assert scores['quality_gate'][key]==(minimum>=5 and worst<=.025)
        record=obj[start][finish]
        def tex_p(x):
            if x>=.001:return f'{x:.4g}'
            if not x:return '0'
            t=math.floor(math.log10(x))
            return f'{x/10**t:.3g}'+r'\cdot10^{'+str(t)+'}'
        for k,value in [('Low',f'{minimum:+.2f}'),('Tail',tex_p(worst)),
                        ('Min',f"{record['median']*1e-6:.3f}"),('P90',f"{record['p90']*1e-6:.3f}"),
                        ('High',f"{record['maximum']*1e-6:.3f}"),('Pass','pass' if scores['quality_gate'][key] else 'fail'),
                        ('Keep','pass' if obj['retention_pass'] else 'fail')]:
            out['read'+key+k]=value
    for k,v in {'BF01Ch':costs['BF01']['retention']['changed'],
                'FQ01Ch':later['readout']['fit']['retention']['changed'],
                'BFs':first['warm_replay_s'],'FQs':later['live_s'],
                'FitBF':first['task_choice_seconds']['BF01'],'FitFQ':later['preparation_s']['fit'],
                'FitWarm8':first['task_choice_seconds']['warm8'],'FitE':later['preparation_s']['uncorrected'],
                'Pin':later['blocks_matched']}.items():
        out['read'+k]=v if type(v)==int else f'{v:.2f}'
    assert out['readE8']==out['readFQ01'] and costs['warm64']['payload_bytes']==606272
    fq=scores['comparisons']['FQ01']
    for arm,ref in [('warm8','Lo'),('E8','Ext')]:
        for field,key in [('corrected','Got'),('broken','Lost')]:
            out['read'+ref+key]=fq[arm][field]
    out['readCore']=costs['warm8']['payload_bytes']
    coarse=doc(src/'domains/verdict.json')
    counts=coarse['domain_counts']
    ctrl=scores['controls']
    assert sum(coarse['n'].values())==len(tasks) and len(counts)==10
    assert all(sum(t[a] for t in counts.values())==sum(items)
               for a,items in responses.items())
    assert all(t[p]>max(t[k] for k in ctrl) for p in ('FQ01','BF01') for t in counts.values())
    assert all(coarse['comparisons'][p][k]['adjusted']=='1/64'
               for p in ('FQ01','BF01') for k in ctrl)
    assert all(t['FQ01']>=t['warm64'] for k,t in counts.items() if k!='banking')
    out.update(readBankF=counts['banking']['FQ01'], readBankL=counts['banking']['warm64'],
               readCoarse=sum(max(t[k] for k in ctrl)for t in counts.values()))
    return out
