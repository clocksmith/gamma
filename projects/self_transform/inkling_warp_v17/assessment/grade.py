"""Summarize all frozen forecasts including ties, family effects and full misses."""
from pathlib import Path
from collections import Counter
import sys,itertools
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'runner'),str(ROOT/'labels')]
from prepare import digest,canonical,read,save,ids,FAMILIES
from contrast import METHODS,CHOICES
from score import score,read_pairs


def counts(y,v):
    assert set(y)==set(v)
    assert all(isinstance(u,str)and len(u)==2 and set(u)<=set('01?')for u in v.values())
    result=score(y,v)
    out=result['overall']
    out['families']=result['by_job']
    out['invalid']=sum('?'in s for s in v.values())
    out['same_decision']=sum(s in ('11','00')for s in v.values())
    assert sum(u==v[k]for k,u in y.items())==out['exact']
    assert out['exact']==out['differ']['exact']+out['agree']['exact']
    return out


def paired(y,left,right):
    pooled={}
    for name in ('all','agree','differ'):
        keys=[k for k,l in y.items()if name=='all'or(l[0]==l[1])==(name=='agree')]
        base={k:int(left[k]==y[k])-int(right[k]==y[k])for k in keys}
        jobs={k[:3]for k in keys}
        groups={j:sum(x for k,x in base.items()if k[:3]==j)for j in jobs}
        assert sum(groups.values())==sum(base.values())
        hist=lambda z:[sum(v>0 for v in z),sum(v==0 for v in z),sum(v<0 for v in z)]
        leave=[sum(base.values())-v for v in groups.values()]or[0]
        pooled[name]=dict(items=hist(base.values()),jobs=hist(groups.values()),margin=sum(base.values()),
            without_one=[min(leave),max(leave)],a_changed=sum(left[k][0]!=right[k][0]for k in keys),
            b_changed=sum(left[k][1]!=right[k][1]for k in keys),per_job=groups)
    return pooled


def compare(y,answers):
    bars={}
    for name,entry in answers.items():
        assert set(y)==set(entry)
        v=counts(y,entry)
        if 'alone' in answers:v['against_separate']=paired(y,entry,answers['alone'])
        stem=name.removeprefix('code-if-unsure-').partition('-')[0]
        if stem in METHODS and stem!=name:
            v['against_raw']=paired(y,entry,answers[stem])
        bars[name]=v
    return bars


def opportunities(y,answers):
    # Hindsight bounds. Never score these as additional deployable methods.
    def record(names):
        keys=set(y)
        cover=lambda arms:sum(any(y[k]==answers[a][k]for a in arms)for k in keys)
        mixtures=[(cover(pair),pair)for pair in itertools.combinations(sorted(names),2)]
        top=max(x for x,_ in mixtures)
        return dict(complete=cover(names),by_role=sum(
                   all(any(answers[n][k][i]==v[i]for n in names)for i in (0,1))for k,v in y.items()),
                    best_pair=top,pair_ties=sum(x==top for x,_ in mixtures),
                    example_pair=next(pair for x,pair in mixtures if x==top))
    return dict(raw=record(METHODS),all_methods=record(sorted(answers)),
                **{k:record([n for n in answers if n==k or n.startswith(k+'-')])
                   for k in METHODS if k!='together'})


def grade(stream,forecasts,also):
    evidence=read(forecasts)
    transferred=read(also)
    fixed=evidence['stream']
    assert len(fixed)==44 and len(transferred['answers'])==5
    late=evidence['later']
    assert len(late)==6
    sequence=ids()
    assert all(set(a)==set(sequence)for a in fixed.values())
    assert all(set(a)==set(sequence[320:])for a in [*late.values(),*transferred['answers'].values()])
    assert digest((stream/'feedback.json').read_bytes())=='5d1a27441d3cf27505e9c688198b4b9bd86abdb4ce386eb82ba7ca5017b2b855'
    assert digest((stream/'later.json').read_bytes())=='595d49ee046b3f06b35a0ea2f703db6ccca1c05d17eabb90414f506367b9a30e'
    teach={x['id']:x['after']for x in read(stream/'feedback.json')['items']}
    y=read_pairs(stream/'later.json')
    assert set(y)==set(sequence[320:]) and list(teach)==sequence[:320]
    early={k:{i:v[i]for i in teach}for k,v in fixed.items()}
    later={k:{i:v[i]for i in y}for k,v in fixed.items()}|late|transferred['answers']
    assert len(later)==55
    all_scores=compare(y,later)
    solo=all_scores['alone']
    for mode in ['alone','set','plain','retrieve']:
        for k in all_scores:
            if not k.startswith(mode+'-'):continue
            a=all_scores[k]
            a['ge_separate']=a['exact']>=solo['exact']and a['differ']['exact']>=solo['differ']['exact']
    primary='plain-change8'
    neutral=[s for s in later if (s=='plain' or s.startswith('plain-')) and s!=primary]
    out=all_scores[primary]
    check=all(out['exact']>=all_scores[s]['exact']and
              out['differ']['exact']>=all_scores[s]['differ']['exact']for s in neutral)
    return dict(forecast=digest(forecasts.read_bytes()),transfer=digest(also.read_bytes()),
                early=compare(teach,early),later=all_scores,total=compare(teach|y,fixed),
                primary=dict(name=primary,matched_separate=out['ge_separate'],matched_neutral=check,
                             budget=evidence['ledger'][primary]['update_limit_ok']),
                upper_bounds=opportunities(y,later))


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions')
    stream,forecasts,transfer,out=map(Path,sys.argv[1:5])
    print(save(out,grade(stream,forecasts,transfer)))
