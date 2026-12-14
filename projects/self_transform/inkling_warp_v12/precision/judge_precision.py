"""Record-only verifier and paired numerical comparisons, no training code."""
from pathlib import Path
import hashlib,json,math,sys
from audit_functions import goals,need,read,SITE
from judge_resident import enrolled

NAMES=['target','s16','s9','s23','fine','ordered','reverse']
SITES={'11':[11,23,35],'17':[17,29,41],'23':[47]}


def pool(rows):
    need(len(rows)>0,'empty statistic')
    sq=math.fsum(v['ss'] for v in rows)
    n=sum(v['n'] for v in rows)
    top=max(v['peak'] for v in rows)
    for v in rows:
        need(v['n']>0 and math.isfinite(v['ss']+v['peak']) and v['peak']>=0,'finite')
        need(v['peak']**2<=v['ss']*(1+1e-10) and v['ss']<=(v['peak']**2)*v['n']*(1+1e-10),'bound')
    return dict(n=n,rms=math.sqrt(sq/n),max=top,ss=sq)


def check_panel(p,target,labels):
    out={}
    for k,count in [('requests',8),('cue',1),('facts',16)]:
        r=p[k]
        ref=target[k]
        need(r['vs']==ref['sha'] and len(bytes.fromhex(r['sha']))==32,'reference logits')
        need(len(r['errors'])==len(r['top'])==count and all(q['n']==200058 for q in r['errors']),'vocabulary')
        errors=pool(r['errors'])
        if r['sha']==ref['sha']:need(errors['ss']==0 and r['top']==ref['top'],'identical')
        out[k]=dict(**errors,top_changes=sum(x!=y for x,y in zip(r['top'],ref['top'],strict=True)))
    f=p['facts']
    out['facts']['correct']=sorted(enrolled(dict(**f,raw_sha=f['sha']),labels))
    out['cue']['gap']=p['cue']['comma']-p['cue']['colon']
    return out


def check_math(data,name,info,prior,arm):
    cases=[]
    sites={}
    for i,steps in SITES.items():
        rec=data[i]
        need([q['step'] for q in rec['input']]==steps,'48-step schedule')
        table=rec['methods'][name]
        group=table['calls']
        need(rec['prior_excluded']==prior[0]['singles'][arm]['stats'][i]['skipped'],'skips')
        need(table['altered_on_excluded']<=rec['prior_excluded'],'affected')
        if name in NAMES[3:]:
            claim=prior[NAMES.index(name)-3]['singles'][arm]
            need(claim['stats'][i]['digest']==table['digest'] and claim['install']==info['move'] and
                 claim['undo']==info['undo'] and info['undo']['sha']==SITE,'projection hashes')
        for x in rec['input']:
            z=group[str(x['step'])]
            need(x['shape'][1]==3072 and all(z[k]['n']==2304*x['shape'][0] for k in
                 ['matrix','product','old_eligible','old_excluded']),'activation layout')
            cases.append((x['step'],z,x['displacement']))
        sites[i]=dict(excluded=rec['prior_excluded'],changed_eligible=table['altered_on_old'],
                      changed_excluded=table['altered_on_excluded'])
    ordered=sorted(cases)
    if name in NAMES[3:]:
        need(info['product_check']==[z['y_sha'] for _,z,d in ordered],'live products')
    m={k:pool([z[k] for _,z,d in ordered]) for k in ['old_eligible','old_excluded','matrix','product']}
    m['weights']=pool([data[i]['methods'][name]['weight'] for i in SITES])
    m['aim']=pool([d for _,z,d in ordered])
    m['sites']=sites
    m['altered_old']=sum(z['changed_eligible'] for z in sites.values())
    m['altered_excluded']=sum(z['changed_excluded'] for z in sites.values())
    m['old_count']=sum(z['excluded'] for z in sites.values())
    return m


def analyze(folder,meta):
    r=lambda s:read(folder/(s+'.json'))
    start=r('open')
    end=r('close')
    paper=read(meta/'functions-run/closing.json')
    need(start['model']==end['whole']==paper['whole'] and start['n']==822 and
         start['root']==end['root']==SITE and start['base']==end['base'],'model restoration')
    labels=read(meta/'retain.json')
    base=check_panel(start['base'],start['base'],labels)
    pin=hashlib.sha256(json.dumps([start['base']['facts']['sha']]).encode()).hexdigest()
    need(pin==paper['facts']['sha'] and start['threads']==6,'initial probes')
    dev=read(meta/'functions.json')['dev']['base']
    earlier=[json.loads(s) for s in (meta/'precision/observed.jsonl').read_text().splitlines()]
    prior=earlier[1:]
    arms={}
    for arm in ('A','Q'):
        need(start['programs'][arm]==dict(n=4092,sha=earlier[0]['packets'][arm]),'packet')
        data=r(arm+'-projection')
        earned=r(arm+'-results')
        panels=earned['panels']
        need(set(panels)==set(NAMES) and earned['controls_peak_bytes']==3*start['live_bytes'],'memory')
        rows={}
        for name in NAMES:
            p=panels[name]
            out=check_panel(p,panels['target'],labels)
            out['projection']=check_math(data,name,p,prior,arm)
            out['new_lost']=sorted(set(base['facts']['correct'])-set(out['facts']['correct']))
            if name in ['target','s23','reverse']:
                tag=arm+'-'+name
                info=r(tag)
                scores=r(tag+'-scored')
                ref=r(arm+'-target-scored')
                need(info['arm']==tag and info['work']['output_ids']==p['generation'],'free generation')
                grade=goals(tag,info,scores,dev)
                out['free']=dict(correct=len(grade['correct']),emitted=info['work']['emitted'],
                           equal_functions=sum(ref[k]['sha']==v['sha'] for k,v in scores.items()),
                           differences=sorted(k for k,v in scores.items() if ref[k]['sha']!=v['sha']),
                           all_ids_identical=p['generation']==panels['target']['generation'])
                for k,v in scores.items():
                    measured=p['agreement'][k]
                    a,b,c=(measured[q] for q in ('same','compared','total'))
                    need(b==min(v['n'],ref[k]['n']) and c==max(v['n'],ref[k]['n']) and 0<=a<=b and
                         (a==c)==(v['sha']==ref[k]['sha']),'position agreement')
                total=sum(w['total'] for w in p['agreement'].values())
                same=sum(w['same'] for w in p['agreement'].values())
                out['free'].update(total=total,same=same,wrong=total-same)
                need(out['free']['all_ids_identical']==(out['free']['equal_functions']==8),'output hashes')
            rows[name]=out
        old,rev=rows['s23'],rows['reverse']
        x,y=old['projection'],rev['projection']
        tests=dict(no_loss=y['altered_old']==0,full=panels['reverse']['move']['total'][2]==0,
                   product=y['product']['ss']<x['product']['ss'],matrix=y['matrix']['ss']<x['matrix']['ss'],
                   logits=rev['requests']['ss']<old['requests']['ss'],
                   top=rev['requests']['top_changes']<=old['requests']['top_changes'],
                   free=rev['free']['equal_functions']>=old['free']['equal_functions'] and rev['free']['wrong']<=old['free']['wrong'])
        arms[arm]=dict(metrics=rows,tests=tests,passed=all(tests.values()))
    return dict(start=base,arms=arms,passes=all(v['passed'] for v in arms.values()),
                elapsed=end['seconds'],high_kib=end['peak_kib'],captured=start['captured_bytes'],
                virtual=start['live_bytes']*3,active=start['live_bytes'],round_trips=8)

if __name__=='__main__':
    print(json.dumps(analyze(*map(Path,sys.argv[1:])),sort_keys=True,indent=1,allow_nan=False))
