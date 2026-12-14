"""Read recorded arrays and top tokens only. No PyTorch or model imports."""
import hashlib,json,math,sys
from pathlib import Path
import loop_judge as judge
from loop_judge import read,require
import peft_score as factual
from select_live import choose

def root(pins,tag):
    h=hashlib.sha256(b'Inkling shared binary16 attention v1\x00')
    for i,q in enumerate(pins):
        require(q['site']==i and judge.valid(q[tag]),'invalid site or hash')
        h.update(bytes([i]))
        h.update(bytes.fromhex(q[tag]))
    return h.hexdigest()

def duration(data,keys,ref='seconds'):
    total=sum(factual.squares(data[k+'_s']) for k in keys.split())
    require(total>0 and math.isclose(total,data[ref],abs_tol=1e-6),'stage timing')

def compare(goals,rows,ref,marks,ret,other):
    drift={'first':[],'exact':[],'later':[], 'positive_changed':[], 'negative_changed':[]}
    for pred,r in zip(rows,ref,strict=True):
        k=r['id']
        require(k==pred['id'],'request identity')
        x,y=pred['argmax'],r['argmax']
        desired=goals[k]['action']
        if x[0]!=y[0]:drift['first'].append(k)
        def decision(m):return 'act' if m==desired else 'text' if m[0]==200004 else 'bad'
        if decision(x)!=decision(y):
            drift['exact'].append(k)
            drift['positive_changed' if goals[k]['move'] else 'negative_changed'].append(k)
        differences=[n for n,(a,b) in enumerate(zip(x,y,strict=True)) if a!=b]
        if differences:
            prefix=min((n for n,t in enumerate(desired) if t!=x[n] or t!=y[n]),default=len(desired))
            drift['later'].extend([k,n] for n in differences if n>prefix)
    drift['fact_winners']=[k for k,(x,y) in enumerate(zip(ret['top'],other['top'],strict=True)) if x!=y]
    drift['fact_decisions']=[k for k,(x,y) in enumerate(zip(factual.labels(ret),factual.labels(other),strict=True)) if x!=y]
    drift['missed']=[k for k in marks['exact']['missed_progress']]
    drift['faithful']=not any(drift[k] for k in ['first','exact','fact_winners','fact_decisions'])
    return drift

def program(folder,key,pins,evidence):
    forward=read(folder/(key+'-install.json'))
    reverse=read(folder/(key+'-undo.json'))
    worker=reverse['reader']
    require(forward['active']==reverse['active']==root(pins,key)
        and forward['base']==reverse['base']==root(pins,'base'),'stale carrier')
    require(worker['method']==key and worker['returned']==34996224 and
              reverse['combined']==worker['rss']+reverse['writer_rss']<55*2**30,'workload')
    for a,b,q in zip(forward['sites'],worker['sites'],pins,strict=True):
        require(b==dict(site=q['site'],entry=q[key],exit=q['base'],adapter=q['adapter'])
                and a['site']==b['site'] and a['active']==b['entry'],'site inverse')
        if evidence is not None:
            z=read(evidence/f"{a['site']:03d}.json")['methods'][key]['install']
            require((a['compressed'],a['rank'],a['header'],a['changes'])==
                    (z['stored'],z['rank_bytes'],z['frame_bytes'],z['changes']),'different compression')
    duration(forward,'pin preflight commit verify')
    duration(worker,'preflight commit check')
    duration(reverse,'pin through_header transfer verify')
    require(reverse['through_header_s']>=worker['seconds'],'reader timing')
    return dict(install_s=forward['seconds'],undo_s=reverse['seconds'],strip_bytes=worker['strip_bytes'],
                rss=reverse['combined'],returned=worker['returned'],
                resident_recovery=0,changes=sum(a['changes'] for a in forward['sites']))

def grade(folder,evidence=None):
    fixed=read('eligible.json')
    methods=fixed['arms']
    pins=fixed['sites']
    require(len(pins)==120 and len(methods)==2 and methods[1]=='phase16','eligible programs')
    first=read(folder/'entry.json')
    end=read(folder/'exit.json')
    require(first['root']==end['root']==root(pins,'base') and
            first['weights']==2*sum(math.prod(v['shape']) for v in pins)==1245708288,'carrier identity')
    require(first['threads']==6 and end['combined']==end['peak']+end['child']<55*2**30 and
            0<end['elapsed_s']<6600,'process conditions')
    source=read(folder/'fetch.json')
    require(source['source']==fixed['source'] and source['source']['revision']==judge.SOURCE,'published file')
    goals=judge.cases()
    gold=[x['gold']=='YES' for x in read('retain.json')]
    require(len(gold)==16 and sum(gold)==8,'balanced questions')
    outputs={}
    answers={}
    cases={}
    targets=(120,240,28311552)
    for key,field in [('base','base'),('unmerged','base'),('merge','ordinary'),*( (k,k) for k in methods)]:
        x=read(folder/(key+'.json'))
        require(x['active']==x['final']==root(pins,field),'loaded model')
        unmerged=key=='unmerged'
        uses=240 if unmerged else 0
        require(x['fp32_factors']==(69992448 if unmerged else 0),'factor views')
        facts=x['retention']
        score=factual.score(facts,gold,targets,uses)
        path=x['histories']
        require(len(path)==12 and math.isclose(sum(a['elapsed_s'] for a in path),x['history_s']),'time')
        for a,p in zip(path,read('input.json')['batches'],strict=True):
            require((a['projections'],a['uses'],a['view_bytes'])==targets and a['overlaid']==uses,'logical reads')
            require(judge.valid(a['sha']) and judge.valid(a['hidden']) and a['nodes']==p['nodes'],'causal inputs')
        require([v['top'] for v in x['isolated']]==[v['argmax'][0] for v in path[0]['records']],'isolated')
        require(0<x['history_s']+x['retention_s']<=x['query_s']<=x['wall_s'],'evaluation timing')
        outputs[key]=[r for a in path for r in a['records']]
        answers[key]=facts
        cases[key]=dict(**judge.scores(goals,outputs[key]),factual=score,execution=x['query_s'],
                         history_s=x['history_s'],retention_s=x['retention_s'],setup_s=x['setup_s'],wall_s=x['wall_s'])
    require(end['pair']['sha']==read(folder/'base.json')['histories'][0]['sha']
             and end['replay']['sha']==answers['base']['sha'],'replay')
    factual.score(end['replay'],gold,targets,0)
    checks=read(folder/'drift.json')
    for k in cases:
        for ref in ['merge','unmerged']:
            cases[k][ref]=compare(goals,outputs[k],outputs[ref],cases[k],answers[k],answers[ref])
        if k!='merge':
            a=checks[dict(base='base',unmerged='teacher')[k]] if k in ['base','unmerged'] else answers[k]
            require(a['sha']==answers[k]['sha'] and all(a[w]==answers[k][w] for w in ('yes','no','top')),'drift identity')
            cases[k]['logits']=factual.compare_logits(a,answers['merge'],'q16')
    changed=read(folder/'external.json')
    require(changed['start']==changed['restored']==[[v['base'],v['adapter']] for v in pins] and
            changed['active']==[[v['ordinary'],v['adapter']] for v in pins] and
            changed['index_size']==430,'ordinary inverse')
    for k in ['install','undo']:
        duration(changed[k],'pin preflight weights factors verification','elapsed_s')
        require(changed[k+'_s']>=changed[k]['elapsed_s'],'enclosing time')
    programs={'merge':dict(install_s=changed['install_s'],undo_s=changed['undo_s'],resident_recovery=34996654)}
    for k in methods:programs[k]=program(folder,k,pins,evidence)
    tests=judge.decision(dict(base=cases['base'],teacher=cases['unmerged']))
    tests['faithful']={k:cases[k]['merge']['faithful'] for k in methods}
    tests['phase_only']=tests['faithful']['phase16'] and not tests['faithful'][methods[0]]
    require(end['child']==max(read(folder/(s+'-undo.json'))['reader']['rss'] for s in methods),'peak receipts')
    return dict(decisions=cases,programs=programs,tests=tests,rules=judge.baselines(goals),
                initial=first,peak=end['combined'],elapsed=end['elapsed_s'],fetch_s=source['elapsed_s'])
if __name__=='__main__':
    print(json.dumps(grade(Path(sys.argv[1]),Path(sys.argv[2]) if len(sys.argv)==3 else None),
                     sort_keys=True,indent=2,allow_nan=False))
