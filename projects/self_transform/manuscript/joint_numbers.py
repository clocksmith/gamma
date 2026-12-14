"""Recheck hashes, aggregate native burden and derive calibration limits."""
from pathlib import Path
from math import prod
from json import loads


def joint_values():
    root=Path('../inkling_warp_v11/native_joint')
    measures=[loads((root/f'measured/{n:03d}.json').read_bytes()) for n in range(120)]
    assert [s['site'] for s in measures]==list(range(120))
    verdict=loads((root/'verdict.json').read_bytes())
    assert verdict['tests']['joint'] and not verdict['tests']['distinct']
    words=sum(prod(s['shape']) for s in measures)
    totals=verdict['storage']
    assert 2*words==totals['weight_bytes']
    rows=[]
    for method,name in [('direct','Direct'),('binary16','Binary 16'),('phase16','Quarter turns 16'),('binary64','Binary 64')]:
        source=0
        families={}
        install=export=0.
        for s in measures:
            a=s['methods'][method]
            r=s['reference']
            i,b=a['install'],a['undo']
            assert i['active']==b['active'] and i['casts']==r['casts'] and i['ordinary']==r['target']
            assert b['restored']==r['initial'] and b['export']==r['adapter']
            source+=b['size']
            install+=i['seconds']
            export+=b['sharing_s']
            families.setdefault(s['key'].split('.self_attn.')[1],[]).append(s)
        assert source==totals['factor_bytes'] and len(families)==5
        assert all(len(q)==24 for q in families.values())
        ratios=[];costs=[]
        for fam in families.values():
            result=[s['methods'][method]['install'] for s in fam]
            ratios.append((sum(z['error'] for z in result)/sum(s['reference']['error'] for s in fam))**.5)
            costs.append(sum(z['cost'] for z in result)/sum(s['methods']['direct']['install']['cost'] for s in fam))
        assert max(ratios)<=1.25
        rows.append(f"{name} & {min(costs):.3f}--{max(costs):.3f} & {max(ratios):.3f} & {install:.1f} & {export:.1f} "+r'\\')
    return dict(jnWords=f"{words:,}",jnBody=f"{source:,}",jnTable='\n'.join(rows),
                jnZip=f"{totals['compressed']:,}",jnFrame=f"{totals['overhead']:,}",
                jnIndex=f"{totals['rank_bytes']:,}")


def duel_values():
    root=Path('../inkling_warp_v11')
    duel=loads((root/'duel/verdict.json').read_bytes())
    top=loads((root/'frontier/verified.json').read_bytes())
    assert duel['blind_locked'] and not duel['holdout_qualified']
    rows=[]
    for key,name in [('solo-S2','Exactly two'),('solo-S4','Amendments'),
                    ('binding-S2','Two people, exactly two'),('binding-S4','Two people, amendments'),
                    ('binding-S1','Two people, disagreement')]:
        g=duel['groups'][key]
        v=g['validation']
        for arm in ('plain_lora','svd_lora'):
            f=g['fit'][arm]['25']
            assert f['ordered']<22 and f['bce']>.35
            assert v[arm]['increasing_ceiling']==top[key][arm]['complete']
        vals=[v[a]['complete_pairs'] for a in ('q16','plain_lora','svd_lora','svd_lora_offset')]
        vals.extend([top[key]['both']['complete'],v['facts' if 'solo' in key else 'role_ridge']['complete_pairs']])
        rows.append(' & '.join([name]+list(map(str,vals)))+r' \\')
    s=duel['groups']['solo-S4']['validation']
    return dict(dvRows='\n'.join(rows),dvOrder=s['svd_lora']['ordered'],dvQ=s['q16']['ordered'],
                dvCeil=s['svd_lora']['increasing_ceiling'],dvIcl=s['icl8']['complete_pairs'])
