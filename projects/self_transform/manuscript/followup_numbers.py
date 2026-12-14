"""The numerical, deployment and generation comparisons have distinct denominators."""
import math
from contrast_numbers import get


def completed_precision():
    q = get('precision/precision-verdict.json')
    time = get('residue_cpu/verdict.json')
    assert q['active']==84934656 and q['round_trips']==8 and q['virtual']==3*q['active']
    assert q['passes'] and time['root']==get('generation/functions-run/closing.json')['root']
    rows = []
    for tag,title in (('A','Turn and waves'),('Q','Two-bit adapter')):
        data = q['arms'][tag]
        assert data['passed'] and all(data['tests'].values())
        s = data['metrics']
        a,b = s['s23'],s['reverse']
        assert all(v['free']['all_ids_identical'] and v['free']['correct']==8 and v['free']['same']==281
                   and not v['new_lost'] for v in (a,b))
        for v in a,b:
            p = v['projection']
            assert p['product']['n']==7047936 and v['requests']['n']==8*200058
            for u in (p['product'],v['requests']):assert math.isclose(u['rms']**2*u['n'],u['ss'])
        p = b['projection']
        assert p['old_count']==(13852 if tag=='A' else 10444) and p['altered_old']==0
        assert p['altered_excluded']==(13851 if tag=='A' else 10444)
        product = [v['projection']['product']['rms'] for v in (a,b)]
        word = [v['requests']['rms'] for v in (a,b)]
        assert product[0]>product[1] and word[0]>word[1]
        rows.append(title+' & '+' & '.join(f'{n*1e6:.3g}' for n in product)+
                    f' & {word[0]:.4f} & {word[1]:.7f}'+r' \\')
    primary,secondary = time['traces']
    assert time['states']==17 and time['pass_primary'] and [v['full'] for v in time['traces']]==[False,True]
    assert [v['all']['below'] for v in time['traces']]==[100,99] and primary['peeled']['count']==14
    assert all(v['all']['count']==100 for v in time['traces'])
    assert all(time['individual']['Q'][k]['median']<time['individual']['A'][k]['median'] for k in ('start','dest'))
    return dict(projectionRepairs='\n'.join(rows),registeredCost=f"{time['registration_s']:.2f}",
                verifiedOne=f"{primary['all']['median']:.3f}",verifiedMax=f"{primary['all']['maximum']:.3f}",
                verifiedPeel=f"{primary['peeled']['median']:.3f}",verifiedBoth=f"{secondary['all']['maximum']:.3f}")


def decision_check():
    old = get('workflows/policies-verdict.json')
    new = get('decisions/decision-verdict.json')
    trie = get('decisions/trie.json')['B']
    assert old['root']==new['root'] and old['whole']==new['whole']
    c = old['scores']
    assert [len(c[k]['correct']) for k in ('A-base','A-lora','B-base','B-lora','B-examples',
             'AB-lora-AB','AB-examples')]==[1,8,0,3,8,1,14]
    assert trie['split']==24 and trie['tokens']==808 and trie['hits']==796
    assert math.isclose(trie['total_nll'],16*math.log(4)) and trie['classes']==trie['best']==4
    assert sum(sum(v['counts']) for v in trie['nodes'])==trie['split']
    p = new['interpreted']
    assert not new['admitted'] and p['B-revised']['partial']==[0,3,0]
    assert all(v['full']==0 for v in p.values()) and all(not v['lost'] for v in new['retention'].values())
    lines = []
    for key,title in (('previous','Ordinary loss'),('revised','Extra decisions')):
        a = new['figures'][key]
        assert a['split']+a['remainder']==a['hit']
        lines.append(f"{title} & {a['split']} & {a['remainder']} & {a['ordered']} & "
                     f"{a['split_nll']:.3f} & {a['all_nll']:.3f}"+r" \\")
    return dict(decisionCheckRows='\n'.join(lines),blindTrieNLL=f"{trie['nll']:.4f}")


def outside_check():
    r = get('dispatch/reported.json')
    assert r['words']['bytes']==9054 and r['words']['jobs']==107 and r['lexical']['jobs']==108
    assert all(x['rejected'] for x in r.values())
    i = get('slot_calls/slot-layout.json')
    v = get('slot_calls/veto.json')
    assert v['inputs']==i['inputs'] and i['dev_unseen_values']==101 and len(i['dev_unseen_types'])==3
    assert sum(bool(set(r['slots'])&set(i['dev_unseen_types'])) for r in i['cases']['dev'])==3
    assert i['fresh']['count']==192 and len(i['cases']['fit'])==256 and len(i['cases']['dev'])==128
    assert v['eligible'] and len(v['arms'])==12 and max(x['exact'] for x in v['arms'].values())==38
    assert v['arms']['features-features-one']['action']==101 and v['arms']['features-features-one']['arguments']==49
    rows = []
    for x in ('words','features'):
        for y in ('words','features'):
            arms = [v['arms'][x+'-'+y+'-'+key] for key in ('free','one','typed')]
            rows.append(f"{x.title()} & {y.title()} & {arms[1]['action']} & {arms[1]['arguments']} & "+
                        ' & '.join(str(z['exact']) for z in arms)+r' \\')
    return dict(outsideSlots='\n'.join(rows))
