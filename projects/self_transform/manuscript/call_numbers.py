"""Working paper links to scored generation. Never requires private token sequences."""
from contrast_numbers import get


def call_ranks():
    q = get('slot_calls/audit.json')
    errors = get('call_parts/decomposition.json')
    arms = q['arms']
    tags = ['base', 'examples', 'r1', 'r2', 'r4', 'r8', 'r16', 'r32']
    assert set(arms) == set(tags) and q['processes']['fit_pins'] == 14
    assert [arms[k]['exact'] for k in tags] == [0,42,26,30,37,37,45,46]
    assert not q['decision']['eligible']
    assert {k for k,v in q['decision']['checks'].items() if not v} == {'retained', 'rank_gap'}
    rows = []
    for tag,name in zip(tags, ['Base','Four examples','1','2','4','8','16','32'], strict=True):
        arm = arms[tag]
        novel = errors['strata']['new'][tag]
        seen = errors['strata']['seen'][tag]
        assert novel['n'] == 101 and seen['n'] == 27
        assert novel['exact']+seen['exact'] == arm['exact']
        retention = arm['retention']
        assert retention['binary'] == retention['full']
        assert retention['lost_binary'] == retention['lost_full']
        if tag.startswith('r'):
            r = int(tag[1:])
            assert arm['packet'] == 48+4*r*3*(2304+3072)
            assert arm['ended'] == arm['valid'] == 128
            n = format(arm['packet'], ',')
            hits = format(arm['fit_hits'], ',')
        else:
            n = hits = '--'
        values = [name,n,hits,arm['action'],arm['arguments'],arm['exact'],novel['exact'],retention['full']]
        rows.append(' & '.join(map(str,values))+r' \\')
    pair = errors['paired']['all']
    assert [pair[x] for x in ('win','loss','both','neither')]==[11,2,35,80]
    assert all(q['paired']['r4'][k]==pair[k] for k in ('win','loss','both','neither'))
    assert sum(pair['gained'].values()) == 11 and sum(pair['lost'].values()) == 2
    assert pair['gained']['fields'] == 5 and pair['lost']['fields'] == 0
    assert not pair['gained']['values'] and not pair['lost']['values']
    assert pair['net'] == q['decision']['net'] == pair['win']-pair['loss'] == 9
    assert [errors['strata']['new'][t]['exact'] for t in ('r32','examples')]==[35,35]
    assert [errors['strata']['seen'][t]['exact'] for t in ('r32','examples')]==[11,7]
    assert q['paired']['examples']['win']==15 and q['paired']['examples']['loss']==11
    assert arms['r4']['retention']['lost_full']==arms['r32']['retention']['lost_full']==[0]
    assert arms['r32']['fit_hits']==3407
    assert q['fit_hits']==1795 and arms['r32']['fit_hits']>=.8*3611
    return dict(callRows='\n'.join(rows),callRankGain=pair['net'],
                callRankA=arms['r4']['exact'],callRankB=arms['r32']['exact'],
                callLargestFit=f"{100*arms['r32']['fit_hits']/3611:.1f}",
                callNovel=errors['strata']['new']['examples']['exact'])


def call_spectra():
    from statistics import median
    roles=get('call_gradients/verdict.json')
    sites=get('call_sites/verdict.json')
    assert sites['matrices']==360 and sites['singular_values']==488448
    assert sites['populations']['predictions']==3611
    r=roles['results']
    assert not roles['dominant'] and not roles['flattened']
    assert not roles['sites_dominant'] and len(roles['sites_flattened'])==1
    assert [r[k]['hits'] for k in ('base','r4','r32')]==[1795,3355,3407]
    assert all(r['r32']['groups'][name]['hits']-r['r4']['groups'][name]['hits']==27
               for name in ('action','field'))
    energy=[]
    dimensions=[]
    for k,label in (('base','Base'),('r4','Rank 4'),('r32','Rank 32')):
        data=sites['states'][k]
        q,d=(data['caps']['predictions'][head] for head in ('q','k'))
        assert q['n']==3611*48*24 and d['n']==3611*48*8
        def dimension(key):
            rows=[a['d90'] for a in data['matrices'] if a['site']==key]
            assert len(rows)==24 and min(rows)>0
            return median(rows)
        vec=[dimension(s) for s in ('q_proj','k_proj','v_proj','o_proj','mlp.gate')]
        if k!='base':assert vec[1]>max(vec[:1]+vec[2:])
        dimensions.append(' & '.join([label,*[f"{x:g}" for x in vec]])+r' \\')
        energy.append(' & '.join([label,f"{r[k]['loss']:.3f}", f"{r[k]['share']:.3f}",
                        f"{r[k]['top4']*100:.2f}",f"{100*q['rate']:.2f}", f"{100*d['rate']:.2f}"])+r' \\')
    return dict(callEnergy='\n'.join(energy),callDims='\n'.join(dimensions),
                callDrop=f"{100*(r['base']['top4']-r['r4']['top4']):.1f}",
                callSyntax=f"{100*r['base']['share']:.1f}",callSpectrumCount=f"{sites['singular_values']:,}")
