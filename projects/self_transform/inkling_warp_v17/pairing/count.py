"""Count changes without choosing or learning a new rule."""
from pathlib import Path
from statistics import mean
import sys
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE.parent/'runner'),str(HERE.parent/'labels')]
from prepare import read,ids,save,digest,FAMILIES
from score import score,read_pairs

def detail(y,answer,base):
    assert y.keys()==answer.keys()==base.keys()
    assert set(answer.values())<={'00','01','10','11'}
    v=score(y,answer)
    h=v['overall']
    different=[k for k,x in y.items()if x[0]!=x[1]]
    h.update(reverse=sum(answer[k]==y[k][::-1]for k in different),
        collapsed=sum(answer[k]in ('00','11')for k in different),
        changed=sum(answer[k]!=base[k]for k in y),
        changed_conflict=sum(answer[k]!=base[k]for k in different),
        correct_by_job={j:g['exact']for j,g in v['by_job'].items()})
    assert h['differ']['total']==h['differ']['exact']+h['reverse']+h['collapsed']
    return h


def analyze(y,observations):
    out={}
    for kind,variants in observations['methods'].items():
        assert set(variants)=={'swap'}|{str(i)for i in range(observations['n'])}
        ref=variants['0']['answers']
        table={i:detail(y,t['answers'],ref) for i,t in variants.items()}
        assert len({t['bytes']for t in variants.values()})==1
        shifted=[s for i,s in table.items()if i not in ('0','swap')]
        def summary(series):
            values=list(series)
            return [min(values),mean(values),max(values)]
        per_job={k:len(shifted)*v-sum(a['correct_by_job'][k]for a in shifted)
                for k,v in table['0']['correct_by_job'].items()}
        assert sum(per_job.values())==len(shifted)*table['0']['exact']-sum(z['exact']for z in shifted)
        out[kind]=dict(results=table,exact=summary(a['exact']for a in shifted),
            conflicts=summary(a['differ']['exact']for a in shifted),family_numerators=per_job,
            wins=sum(z>0 for z in per_job.values()),ties=sum(z==0 for z in per_job.values()),
            losses=sum(z<0 for z in per_job.values()),bytes=variants['0']['bytes'])
    return dict(paired=out,modal=detail(y,observations['modal'],observations['modal']))


def count(key,packet,main,results):
    assert digest(key.read_bytes())=='595d49ee046b3f06b35a0ea2f703db6ccca1c05d17eabb90414f506367b9a30e'
    y=read_pairs(key)
    current=read(packet)
    original=read(main)
    assert set(y)==set(ids()[320:]) and current['n']==16
    assert set(current['methods'])=={'change8','calibrated','terminal','lora4'}
    for method,row in current['methods'].items():
        assert row['0']['answers']=={k:original['stream']['plain-'+method][k]for k in y}
    new=analyze(y,current)
    assert all(set(r['family_numerators'])==set(FAMILIES)for r in new['paired'].values())
    new['input']=digest(packet.read_bytes())
    new['main']=digest(main.read_bytes())
    print(save(results,new))


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions')
    count(*map(Path,sys.argv[1:5]))
