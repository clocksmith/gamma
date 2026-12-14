"""Re-score free functions, full logits, and storage from the logged data alone."""
from pathlib import Path
import sys,json,math
from audit_functions import goals,read,need,SITE
from audit_split import projections,report as previous
from judge_precision import pool,check_panel


def judge(folder,parent):
    source=parent/'bands'
    cases=[json.loads(l) for l in (source/'matrices.jsonl').read_text().splitlines()]
    before=parent/'precision-run'
    split=parent/'split-run'
    metrics=previous(split,parent)
    header=read(folder/'open.json')
    original=read(before/'open.json')
    last=read(folder/'close.json')
    need(header['model']==metrics['whole']==last['whole'] and header['root']==last['root']==SITE and
         header['base']==original['base']==last['base'] and header['sequences']==original['sequences']
         and header['threads']==6 and last['n']==822,'full recovery')
    reports={}
    for arm,expected in [('A',cases[0]),('Q',cases[-1])]:
        tag=arm+'-direct'
        p=read(folder/(arm+'-results.json'))
        need(expected['path'][0]==p['install'] and expected['path'][1]==p['undo'] and
             p['undo']['sha']==SITE and expected['report']==p['report'],'fixed library')
        if arm=='A':need(bytes.fromhex(p['report']['packed'])==b'\xaa'*72,'direct seven')
        need(p['target_bytes']==84934656 and p['register_s']>0 and p['apply_s']>0 and p['rollback_s']>0,'costs')
        observed=read(folder/(arm+'-projection.json'))
        target=read(before/(arm+'-results.json'))['panels']['target']
        old=metrics['actions'][arm]
        ref=read(before/(arm+'-projection.json'))
        known={'expected':{k:r['outputs'][arm] for k,r in expected['oracle'].items()}}
        product=projections(observed,'direct',p,ref,known)
        check=math.fsum(u['error']['squared'] for u in expected['oracle'].values())
        need(math.isclose(check,product['weight']['ss'],rel_tol=1e-8,abs_tol=1e-18),'movement error')
        info=read(folder/(tag+'.json'))
        scores=read(folder/(tag+'-scored.json'))
        ask=check_panel(p,target,read(parent/'retain.json'))
        dev=read(parent/'functions.json')['dev']['base']
        full=goals(tag,info,scores,dev)
        target_scores=read(before/(arm+'-target-scored.json'))
        agreement=p['agreement']
        need(info['arm']==tag and info['work']['output_ids']==p['output'],'key')
        changed=[]
        for key,u in scores.items():
            a=agreement[key]
            goal=target_scores[key]
            need(a['compared']==min(u['n'],goal['n']) and a['total']==max(u['n'],goal['n']) and
                 0<=a['same']<=a['compared'] and (a['same']==a['total'])==(u['sha']==goal['sha']),'words')
            if goal['sha']!=u['sha']:changed.append(key)
        need((p['output']==target['generation'])==(not changed),'free generation digest')
        correct=sum(v['same'] for v in agreement.values())
        total=sum(v['total'] for v in agreement.values())
        z=read(folder/(arm+'-trajectory.json'))
        goal=z['reference']
        now=z['actual']
        prior=read(split/(arm+'-trajectory.json'))
        n=z['positions']
        need(n==prior['positions']==len(now['errors']) and goal==prior['variants']['target'] and
             all(u['n']==200058 for u in now['errors']),'matching positions')
        need(now['vs']==goal['sha'] and now['reference_sha']==goal['choice_sha'] and
             now['truth_sha']==goal['truth_sha'],'trajectory')
        for k in ('replay','changed'):
            need(now[k]==sorted(set(now[k])) and all(0<=j<n for j in now[k]),'tokens')
        need((not now['changed'])==(now['choice_sha']==goal['choice_sha']) and
             (not now['replay'])==(now['choice_sha']==goal['truth_sha']),'parity')
        trajectory=pool(now['errors'])
        need((trajectory['ss']==0)==(now['sha']==goal['sha']),'trajectory comparison')
        previous_case=old['cases']['b7']
        tests=dict(eligible=product['changed_eligible']==0,
                   product=product['product']['ss']<previous_case['project']['product']['ss'],
                   trajectory=trajectory['ss']<old['path']['b7']['ss'],
                   tokens=(total-correct<=previous_case['free']['wrong'] and len(now['changed'])<=old['path']['b7']['changed']))
        reports[arm]=dict(**ask,project=product,path=dict(**trajectory,changed=now['changed'],replay=now['replay']),
            free=dict(**full,wrong=total-correct,total=total,same=correct,differences=sorted(changed)),
            conditions=tests,passes=all(tests.values()),
            costs={k:p[k] for k in ('register_s','apply_s','rollback_s','s')})
    return dict(arms=reports,eligible_for_numerical_claim=all(r['passes'] for r in reports.values()),
         whole=last['whole'],root=SITE,elapsed_s=last['s'],peak_kib=last['peak_kib'])


if __name__=='__main__':print(json.dumps(judge(*map(Path,sys.argv[1:])),allow_nan=False,sort_keys=True,indent=1))
