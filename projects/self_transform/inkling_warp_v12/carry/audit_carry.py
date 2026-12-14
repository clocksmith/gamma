"""Receipt-only audit. No tensor dependencies or calls to the implementation."""
import hashlib
import itertools
import json
import math
import sys
from pathlib import Path

CHOICES=('swap7','swap3','swap1','direct1')
ALL=sorted(''.join(s) for j in (1,2,3) for s in itertools.permutations('ABC',j))
SITES=('11','17','23')
TESTS=('learned','mixed','heavy')
G=2**23


def need(x):
    if not x:raise ValueError('audit failed')


def summary(q):
    items=q['reports']
    states={s:{k:items[s]['orders'][k] for k in ALL} for s in SITES}
    def pool(sites,stateset):
        records=[states[s][k] for s in sites for k in stateset]
        energy=math.fsum(x['energy'] for x in records)
        need(energy>0 and all(math.isfinite(x['energy']) for x in records))
        out={}
        for choice in ('tags',)+CHOICES:
            scores=[rec['tags'] if choice=='tags' else rec['fixed'][choice] for rec in records]
            rejections=sum(z['refused'] for z in scores)
            if rejections:
                need(choice in ('swap7','swap3'))
                out[choice]=dict(refused=rejections)
                continue
            error=math.fsum(y['squared'] for y in scores)
            maximum=max(y['maximum'] for y in scores)
            need(0<=error<math.inf and 0<=maximum<math.inf)
            out[choice]=dict(relative=math.sqrt(error/energy),worst=maximum,error=error)
        feasible=[s for s in CHOICES if 'error' in out[s]]
        best=min(feasible,key=lambda x:out[x]['error'])
        return dict(energy=energy,results=out,best=best,relative_to_tags=out[best]['relative']/out['tags']['relative'])
    joint=pool(SITES,ALL)
    sites={s:pool([s],ALL) for s in SITES}
    site_error=math.fsum(x['results'][x['best']]['error'] for x in sites.values())
    joint['site_oracle']=math.sqrt(site_error/joint['energy'])
    joint['oracle_ratio']=joint['site_oracle']/joint['results']['tags']['relative']
    joint['site_best']={k:v['best'] for k,v in sites.items()}
    for site in SITES:
        item=items[site]
        need(set(item['orders'])==set(ALL) and sum(item['counts'])==2304*2048)
        need(0<=item['lowered']<=item['steps']<=2*item['lowered'])
        need(item['groups']*4==item['addresses'] and item['groups']<=sum(item['counts'][1:])<=item['addresses'])
        for state,n in item['orders'].items():
            need(len(bytes.fromhex(n['digest']))==32 and 0<n['changed']<=2304*2048)
            need(0<=n['propagated']<=item['addresses'] and not n['tags']['refused'])
            for choice,values in n['fixed'].items():
                before=len(state)>1 and item['orders'][state[:-1]]['fixed'][choice]['refused']
                if values['refused']:
                    need(before==values['prefix'] and (before or values['words']>0))
                else:need(not before)
    joint['singles']={k:pool(SITES,[k]) for k in 'ABC'}
    joint['classes']=[sum(items[s]['counts'][i] for s in SITES) for i in range(4)]
    joint['lowered']=sum(x['lowered'] for x in items.values())
    joint['steps']=sum(x['steps'] for x in items.values())
    joint['changed_coarse_in_affected_groups']={name:sum(x['orders'][name]['propagated'] for x in items.values()) for name in ALL}
    return joint


def stream(q):
    visits=[letter for state in ALL for letter in (state,'')]+list('ABC')+[
      it for p in itertools.permutations('ABC') for it in (''.join(p),''.join(p[1:]))]+['']
    need([r['want'] for r in q['stream']]==visits)
    seen={'':q['root']}
    last=''
    count=0
    for record in q['stream']:
        state=record['want']
        need(record['sha']==seen.setdefault(state,record['sha']))
        need(len(bytes.fromhex(record['sha']))==32 and set(record['site'])==set(SITES))
        j=0
        while j<min(len(state),len(last)) and last[j]==state[j]:j+=1
        steps=[-' ABC'.index(k) for k in last[j:][::-1]]+[' ABC'.index(k) for k in state[j:]]
        need(steps==record['ops'] and 1<=len(steps)<=6)
        count+=int(len(last)==3 and last[1:]==state and len(steps)==5)
        for k,item in record['site'].items():
            r=q['reports'][k]
            need(item[0]==0 and item[1:5]==r['counts'] and item[5]==(0 if last else r['steps']))
            if not last:need(item[-1]==r['orders'][state]['changed'])
        last=state
    need(len(seen)==16 and count==6 and last=='')
    return dict(states=len(seen),transitions=len(visits),peels=count,images=len(set(seen.values())))


def audit():
    scalar=json.loads(Path('scalar.json').read_text())
    more=json.loads(Path('stress.json').read_text())
    shake=more['stress']
    need(scalar['within_bound']==32306 and scalar['eligible']==32768 and scalar['enumerated']==65536)
    need(scalar['encoded']=={'0':4607,'1':28161,'3':28161,'7':28161} and
         scalar['unique_images']==89090 and max(scalar['max_nonzero_center'].values())<G//512)
    need(shake['n']==32306*12 and shake['tiny']==26624*12 and shake['cases']==32306*12*15 and
         min(shake['signs'])>0 and sorted(shake['hashes'])==ALL and len(more['refusals'])==21)
    need([d['menu'] for d in more['random']]==list(TESTS) and more['random'][1]['lowered']>0)
    r=[json.loads(x) for x in Path('matrices.jsonl').read_text().splitlines()]
    old=[json.loads(x) for x in Path('../residues/observed.jsonl').read_text().splitlines()]
    need([z['menu'] for z in r]==list(TESTS) and all(x['size']==12276 and x['root']==old[0]['origin'] for x in r))
    need(r[0]['packets']==[old[0]['packets'][k] for k in 'ABC'] and r[1]['packets'][:2]==r[0]['packets'][:2])
    checks={x['menu']:stream(x) for x in r}
    scores={x['menu']:summary(x) for x in r}
    for name in 'ABC':
        seven=scores['learned']['singles'][name]['results']['swap7']['error']
        past=math.fsum(z['loss'] for z in old[-1]['singles'][name]['stats'].values())/G**2
        need(math.isclose(seven,past,rel_tol=1e-9,abs_tol=1e-13))
    widths=scores['learned']['classes']
    rare=sum(widths[1:])
    need(all(sum(y['classes'][1:])==rare for y in scores.values()))
    gate=dict(learned_within_2x=scores['learned']['results']['tags']['relative']<=2*scores['learned']['results']['swap7']['relative'],
        mixed_improvement_2x=scores['mixed']['relative_to_tags']>=2,
        needs_width_change=any(x['lowered'] for x in scores.values()),all_three_exact=True)
    return dict(gate=gate,passes=all(gate.values()),sha=r[0]['root'],checks=checks,scores=scores,
            external=dict(two_bit_dense=sum(widths)//4,addresses=rare,packed_sparse=3*rare+(rare+3)//4),
            payload=r[0]['size'],expanded_peak=max(a['scratch'] for rec in r for a in rec['stream']))


def tables(f):
    def fmt(x):return f"{x['relative']*100:.7f}" if 'relative' in x else 'refused'
    print('# Magnitude range and distortion\n')
    print('Every width is tested against the same unbounded integer-center motion added to the original expansion. Entries are pooled relative movement errors in **percent**. Any prefix overflow removes that constant from the entire menu. The fourth column of methods changes the rendering of the one-bit control while a program is active.\n')
    print('| Menu | Seven | Three | One | Direct one | Site oracle | Variable | Best constant / variable |')
    print('|---|---:|---:|---:|---:|---:|---:|---:|')
    for name,d in f['scores'].items():
        print('|',name,'|',' | '.join(fmt(d['results'][k]) for k in CHOICES),
              f"| {d['site_oracle']*100:.7f} | {fmt(d['results']['tags'])} | {d['relative_to_tags']:.3f} |")
    print('\nA site oracle chooses the lowest pooled error independently at each site from constant rules valid throughout that site. Choices and absolute maxima are given in [the audit](verdict.json). A control keeping the exact same decisions in an external table can match the variable column.\n')
    print('| Menu | On grid | One | Three | Seven | Words shortened | Width reductions |')
    print('|---|---:|---:|---:|---:|---:|---:|')
    for name,d in f['scores'].items():print('|',name,'|',' | '.join(f'{n:,}' for n in d['classes']+[d['lowered'],d['steps']]),'|')
    print('\n## Learned instructions alone\n')
    print('| Instruction | Old seven % | Variable % | Old max | Variable max |')
    print('|---|---:|---:|---:|---:|')
    for k,r in f['scores']['learned']['singles'].items():
        old=r['results']['swap7']
        var=r['results']['tags']
        print(f"| {k} | {fmt(old)} | {fmt(var)} | {old['worst']:.8g} | {var['worst']:.8g} |")
    print('\nThe 15 numerical states reuse weights and programs. The sums describe a finite workload. They do not constitute independent task examples.')


if __name__=='__main__':
    result=audit()
    if sys.argv[1:]==['--table']:tables(result)
    else:print(json.dumps(result,indent=2,sort_keys=True,allow_nan=False))
