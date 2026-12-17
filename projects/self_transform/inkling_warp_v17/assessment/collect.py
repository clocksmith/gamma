"""Collect the exact decisions and costs before permitting any grading."""
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import sys,statistics
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path[:0]=[str(ROOT/'readout'),str(ROOT/'runner'),str(ROOT/'peer'),str(ROOT.parent/'inkling_warp_v16')]
from prepare import save,digest,ids,read,canonical
from contrast import compare,recording,METHODS,CHOICES
from records import extract
from model import kinds,roles,SIZES,UNIQUE_ROLES
import importlib.util


def larger(home,book,toy):
    spec=importlib.util.spec_from_file_location('bigger',ROOT/'peer/audit.py')
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    with TemporaryDirectory()as tmp:
        path=Path(tmp)/'copy'
        extract(home/('larger-practice.zip'if toy else 'larger-main.zip'),path)
        timings,out=module.verify(path,book,toy)
        assert read(path/'audit.json')==timings
    assert set(out)==set(METHODS[1:]+['A','B'])
    both={key:((v or '?')+(out['B'][key]or'?'))for key,v in out['A'].items()}
    assert set(out['A'])==set(out['B'])
    forms={name:{k:(q or '??') for k,q in out[name].items()}for name in METHODS[1:]}
    forms['alone']=both
    expected=set(both)if toy else set(ids()[320:])
    assert all(set(t)==expected and all(p in CHOICES or ('?'in p and len(p)==2)for p in t.values())
               for t in forms.values())
    return {'larger-'+n:answers for n,answers in forms.items()},timings


def readers(src,name,report,original,fitbase,practice=False):
    count=2 if practice else 20
    keys=['fit/lessons.json','after/advice.json','repeat/advice.json']
    fit,use,again=[read(src/s)for s in keys]
    pin=digest((src/keys[0]).read_bytes())
    assert pin==use['input_fit']==again['input_fit']
    status=read(src/'divide/parity.json')
    assert status['mode']==name and status['mismatches']==0 and status['delta']<.0002
    assert status['input']==report['inputs']
    assert status['before']==fit['part'] and status['after']==use['part']==again['part']
    assert fit['trace_bytes']+use['trace_bytes']<=report['samples']
    assert fit['sources']==use['sources']==again['sources']=={
        s:digest((fitbase/s).read_bytes())for s in ['extract.py','learn.py','model.py','../runner/prepare.py']}
    for m in (fit,use,again):
        assert set(m['results'])==set(kinds(name)) and m['mode']==name
    teach=[f'try-{i}'for i in range(4)]if practice else ids()[:320]
    later=[f'try-{i}'for i in range(4,6)]if practice else ids()[320:]
    decisions,costs={},{}
    for k in kinds(name):
        arm=name+'-'+k
        d,t,r=[q['results'][k]for q in (fit,use,again)]
        assert t['answers']==r['answers'] and t['scores']==r['scores']
        assert list(sorted(d['answers']))==sorted(teach) and sorted(t['answers'])==sorted(later)
        out=d['answers']|t['answers']
        assert set(out)==set(original) and set(out.values())<=set(CHOICES)
        assert all(original[u]==out[u]for u in teach[:count])
        assert d['mode']==name and d['kind']==k and len(d['files'])==count
        assert sorted(d['files'])==sorted(report['confirmation_by_job'])
        projects=roles(name,k)
        sizes=[]
        for j,role in d['files'].items():
            assert sorted(role)==projects
            for p,spec in role.items():
                assert spec['name']==f'{j}-{p}.skill'
                a=spec['address']
                assert [a['mode'],a['kind'],a['job'],a['role']]==[name,k,j,p]
                assert len(a['root'])==len(spec['sha256'])==64
                assert 0<spec['bytes']<=1024*SIZES[k]
                sizes.append(spec['bytes'])
        assert d['bytes']==sum(sizes)
        assert t['role_checks']==r['role_checks']==(2*len(later) if len(projects)==2 else 0)
        assert t['isolated_prompt']==bool(t['role_checks']and name in UNIQUE_ROLES)
        assert d['update_ns'].keys()==d['files'].keys()
        peak=max(report['confirmation_by_job'][j]+d['update_ns'][j]/1e6 for j in d['files'])
        decisions[arm]=out
        costs[arm]=dict(source=name,files=sum(sizes),largest=max(sizes),count=len(sizes),
            role_checks=t['role_checks'],isolated=t['isolated_prompt'],update_limit_ok=peak<=60000,
            update_peak_ms=peak,extra_train_ms=d['total_ns']/1e6,extra_use_ms=t['apply_total_ns']/1e6,
            extra_check_ms=t['recheck_ns']/1e6,source_worker_ms=report['total_ms'],
            retained_teaching_bytes=fit['trace_bytes']+fit['queue_bytes'],
            training_ns=sum(d['update_ns'].values()),extra_median_ns=statistics.median(t['use_ns'].values()),
            import_and_load_ns=[fit['preparation_ns'],use['preparation_ns']],group_maxrss=max(fit['maxrss_bytes'],use['maxrss_bytes']))
    return decisions,costs


def collect(home,book,train,code,toy):
    stem='practice-' if toy else 'main-'
    answers,metrics=compare(home,stem,toy)
    for count,name in enumerate(METHODS,1):
        p=home/(stem+name+'.zip')
        if name=='together':continue
        _,report,_=recording(p,name,toy)
        more,time=readers(train/f'r{count}',name,report,answers[name],ROOT/'readout',toy)
        assert not answers.keys()&more.keys()
        answers.update(more)
        metrics.update(time)
    assert len(answers)==44
    large,cost=larger(home,book,toy)
    if not toy:
        pred=read(code/'answers.json')
        record=read(code/'execution.json')
        assert digest((code/'answers.json').read_bytes())==record['answers']=='c0fa7c24cf2ddc4a03677f6a249467692db72b9f911de70164c2f8ace931d923'
        assert record['solver']=='d9a5f75a19e77498a57ab847dfc39ae712689da7ef9efb9ac707ba8999ade277'
        assert record['order_repeat']and record['teaching']==320
        assert set(pred)==set(ids()) and set(pred.values())<=set(CHOICES)
        large['code']={k:pred[k]for k in ids()[320:]}
        metrics['code']=record
    return dict(stream=answers,later=large,larger_cost=cost,ledger=metrics)


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions')
    folder,book,training,code,result=map(Path,sys.argv[1:6])
    trial=len(sys.argv)>6 and sys.argv[6]=='--trial'
    print(save(result,collect(folder,book,training,code,trial)))
