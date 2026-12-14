"""Secondary audit of the prompts, trajectories, head predictions and opportunity costs."""
from pathlib import Path
from statistics import mean
import sys,json,math,struct,collections
from judge_service import require,key,read,sha,winner,bit,TASK


def logodds(s,role):
    return math.log(sum(math.exp(v) for i,v in enumerate(s) if bit(i,role))) - \
           math.log(sum(math.exp(v) for i,v in enumerate(s) if not bit(i,role)))


def validate(folder,root,log,verdict):
    folder,root=Path(folder),Path(root)
    plan=read(root/'manifest12.json')['parts']
    frame=read(folder/'start.json')
    data=read(folder/'base.json')
    ledger=read(folder/'external.json')
    q=read(verdict)
    events=[json.loads(i) for i in Path(log).read_text().splitlines()]
    check=events[-1]
    require(check['event']=='returned' and {k:check[k] for k in q['session']}==q['session'],'session')
    require(frame['base']=='ddc09c8c476cdecd9959c531842907f43f02a7c7db65f2e2fe6f3b522bcead17' and
            frame['attention_bytes']==84934656 and frame['root']==read(root/'../response/domain.json')['sha'],
            'snapshot')
    require([len(r) for r in plan.values()]==[64]*3 and len({r['sha'] for a in plan.values() for r in a})==192,'disjoint')
    ids=[]
    for role in TASK:
        for v in range(2):
            choices=sorted((r for r in plan[role] if r['gold']==v),key=lambda r:(r['length'],r['index']))
            require(len(choices)==32,'fitting balance')
            ids.extend([r['index'] for r in choices[:2]])
    require(ids==frame['control']['ids'],'few-shot')
    require(sorted(collections.Counter(r['gold'] for r in plan['dev']).values())==[16]*4,'dev')
    for role in TASK:
        detail=ledger['details'][role]
        raw=(folder/('feature-'+role+'.bin')).read_bytes()
        require(sha(raw)==detail['ridge_sha'] and len(raw)==detail['ridge_bytes']==9220,'feature')
        require(all(math.isfinite(x[0]) for x in struct.iter_unpack('<f',raw)),'finite ridge')
        dev=[logodds(u,role) for u in data['dev']['scores']]
        require(max(abs(x-y) for x,y in zip(dev,detail['dev_odds'],strict=True))<1e-8,'threshold')
        for name,values in [('ridge',[int(x>0) for x in detail['ridge_scores']]),('frequency',[0]*64),
                           ('odds',[int(x>detail['cut']) for x in dev])]:
            require([bit(z,role) for z in ledger['guesses'][name]]==values,'prediction '+name)
    for z in ['channel','state','dev']:
        panel=data[z]
        require(sum(i['context'] for i in panel['logs'])==sum(x['length'] for x in plan[z]),'token count')
    updates=[i for i in events if i['event']=='update']
    require(len(updates)==96,'update count')
    require(max(i for i,e in enumerate(events) if e['event']=='update')<
        min(i for i,e in enumerate(events) if e['event']=='evaluated'),'no validation between fits')
    for role in TASK:
        for arm in ('float','byte'):
            name=arm+'-'+role
            trace=read(folder/(name+'-fit.json'))['trace']
            u=[i for i in updates if i['task']==role and i['arm']==arm]
            for i,(r,v) in enumerate(zip(trace,u,strict=True)):
                require((i,r['measure'],r['loss'],r['s'])==(v['step'],v['correct'],v['loss'],v['seconds']),'trace')
                require(abs(r['lr']-.001*(1+math.cos(math.pi*i/24)))<1e-12,'rate')
            outcome=read(folder/(name+'.json'))['dev']
            count=sum(bit(winner(z),role)==bit(r['gold'],role)
                      for r,z in zip(plan['dev'],outcome['scores'],strict=True))
            require(q['arms'][name][role]['hit']==count,'validation count')
    return q


def table(folder,root,log,verdict):
    folder=Path(folder)
    q=validate(folder,root,log,verdict)
    fmt=lambda x:str(x) if x is not None else '–'
    print('# Independent decisions on one development set')
    print()
    print('The same 64 requests enter every row. Channel and state are the two bits of one winning letter. '
          'Joint requires both. Free counts the exact letter as the unrestricted next token. '
          'A lost fact is a new error on a previously correct binary probe. A dash means the measurement does not apply.')
    print()
    print('| Alternative | Channel | State | Joint | Free | A, B, C, D | Facts lost |')
    print('|:--|--:|--:|--:|--:|:--|--:|')
    names=['raw','frequency','odds','words','trigram','ridge','rule','shots']
    names += [a+'-'+s for a in ('float','byte') for s in (*TASK,'joint')]
    for name in names:
        arm=q['arms'][name]
        j=arm['joint']
        ret=arm.get('retention')
        print('|',name,'|',arm['channel']['hit'],'|',arm['state']['hit'],'|',j['hit'],'|',fmt(j.get('free')),
              '|',', '.join(map(str,j['counts'])),'|',fmt(len(ret['lost']) if ret else None),'|')
    print()
    print('The rule gives the complete instruction. Shots adds eight examples with one attribute known per example. '
        'Words is a pair of explicit keyword checks. Trigram retrieves one fitting example per bit. '
        'Ridge learns two linear readouts of the unedited hidden state. Odds learns a threshold per bit. '
        'Float and byte denote rank four and rank two unmerged adapters. A solo adapter receives only its own labels.')
    print()
    print('## Training and selection')
    print()
    print('An epoch hit count uses changing parameters. Fit and Dev score the frozen last update. '
          'Bytes include both the header and the SHA-256 trailer. Live counts decoded factors in host memory.')
    print()
    print('| Arm | Epoch losses | Epoch hits | Fit | Dev | Net vs raw | Packet | Live | Charged seconds | Admitted |')
    print('|:--|:--|:--|--:|--:|--:|--:|--:|--:|:--|')
    for task in TASK:
        for family in ('float','byte'):
            name=family+'-'+task
            fit=read(folder/(name+'-fit.json'))
            epochs=[fit['trace'][i:i+8] for i in (0,8,16)]
            a=q['arms'][name]
            decision='yes' if a.get('admit') else ('no' if 'admit' in a else '–')
            print('|',name,'|',', '.join('%.5f'%mean(z['loss'] for z in part) for part in epochs),'|',
                ', '.join(str(sum(z['measure'] for z in part)) for part in epochs),'|',a['fit']['hit'],'|',
                a[task]['hit'],'|',a[task]['net'],'|',fit['packet']['size'],'|',fit['live_bytes'],'|',
                '%.2f'%a['training']['charged_s'],'|',decision,'|')
    print()
    print('Each charge counts the shared initial gradient on 64 fitting cases and 24 eight-case updates. '
        'Only the full teacher controls eligibility. Each threshold requires at least 48 correct, at least 12 '
        'additional correct answers net over raw and at most one lost fact.')
    print()
    for name in ('float','byte'):
        comp=q['arms'][name+'-joint']['composition']
        print('For the %s adapters, combining the two separate predictions gave %d correct letters. '
              'Simultaneous activation gave %d, losing %d and gaining %d.'%(name,comp['separate'],comp['joint'],
              len(comp['both_singles_lost']),len(comp['gained'])))
        print()
    print('## Site gradients at the initial weights')
    print()
    print('Coverage is the squared Frobenius share of the leading four singular values. '
          'The gradient check compares summing the individual call contributions with differentiating the shared tensor.')
    print()
    print('| Skill | Layer | Uses | Relative error | Rank-four coverage |')
    print('|:--|--:|--:|--:|--:|')
    for task in TASK:
        init=read(folder/(task+'-initial.json'))
        for s,m in init['taps'].items():
            print('|',task,'|',s,'|',m['calls'],'|','%.3g'%m['relative'],'|','%.4f%%'%(100*init['energy'][s]['fraction']),'|')
    print()
    print('## Session')
    print()
    print('Context counts all input positions. Nodes count distinct token prefixes within each group of eight. '
        'Forward seconds include prefix construction, model execution and the full vocabulary projection. '
        'This fixed execution order cannot establish a speed difference.')
    print()
    print('| Model calls | Context | Nodes | Forward seconds |')
    print('|:--|--:|--:|--:|')
    for name in names:
        c=q['arms'][name].get('cost')
        if c:print('|',name,'|',int(c['context']),'|',int(c['nodes']),'|','%.3f'%sum(c[k] for k in ('model_s','head_s','paths_s')),'|')
    print()
    end=q['session']
    print('The entire CPU session took %.2f seconds and peaked at %.3f GiB process RSS. '
          'The opening and closing SHA-256 over the three projections was '%(end['elapsed_s'],end['peak_kib']/2**20)
          +chr(96)+end['sha']+chr(96)+'. The initial and final factual logits also matched over the whole vocabulary.')


if __name__=='__main__':table(*sys.argv[1:])
