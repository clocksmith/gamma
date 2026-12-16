"""Compare four ordinary retrieved prompts against the lexical controls."""
import json
import sys
from desks import DESKS
from desk_report import cost,verified
from trials_report import grades,INPUTS,SCHEMA
from recount import require,base,logits,RAW

MODES=('eight','subject')


def describe():
    doc=json.loads((RAW/'subject-folds.json').read_bytes())
    require(doc['sha']=='143569237508df48b3df2d93f5750441866996db50494d88f848ec264ed89b97','payload')
    print('# Can four complementary examples improve field selection?\n')
    print('Exploratory fitting folds. The action and all names may occur in separate demonstrations. '
          'One match requires a single demonstration of the same action and exact sequence of names.\n')
    print('| Selection | Action available | Action and names | One match |')
    print('|---|---:|---:|---:|')
    for m in ('near',*MODES):
        byfold=[r[m]for r in doc['folds']]
        require(len(byfold)==4 and all(0<=c<=b<=a<=64 for a,b,c in byfold),'four folds')
        print('|',m,'|',' | '.join(str(sum(l))for l in zip(*byfold)),'|')
    print(f"\nSubject uses {doc['support_B']:,} bytes of cached fitting states plus {doc['query_B']:,} bytes "
          f"across test requests. Producing them takes a separate model evaluation on {doc['fit_tokens']:,} "
          f"support and {doc['request_tokens']:,} test tokens before prefix sharing.")
    return doc


def report(label):
    doc=describe()
    prev,p=grades('usual01')
    arms=[d+'_'+MODES[(i+j)%2]for i,d in enumerate(DESKS)for j in range(2)]
    log,rows=verified(label,arms)
    events=lambda e:[x for x in log if x['event']==e]
    study,=events('retrieval')
    require(study['schema']==SCHEMA and study['input']==INPUTS and study['selection']==doc['sha'],'input')
    require(log[-1]['seconds']<6300,'time')
    for e in ('active','decode','restored'):
        require([r['arm']for r in events(e)]==arms,'order')
    for i,a in enumerate(arms):
        held=events('active')[i]
        end=events('restored')[i]
        require(held['kept']==15 and held['sha']==end['sha']==logits and end['model']==(base if i%2 else None),'recover')
        expected,=[q for q in prev if q['event']=='decode' and q['arm']==a.split('_')[0]+'_near']
        require(expected['count']==len(rows[a]) and all(q['valid'] and q['ended'] for q in rows[a]),'fields')
    groups={m:p[m]['items'] for m in ('near','shared')}
    for m in MODES:
        groups[m]=[x for d in DESKS for x in rows[d+'_'+m]]
        require(sum(x['prefix'] for x in events('batch') if x['arm'].endswith('_'+m))==doc[m][2],'charge')
    ref={q['case'] for q in groups['near']}
    hit={m:{q['case']for q in v if q['exact']} for m,v in groups.items()}
    print('\n## Calls on the 128 development requests\n')
    print('| Method | Correct action | Exact fields | Complete | Gained vs near | Lost vs near |')
    print('|---|---:|---:|---:|---:|---:|')
    for m,v in groups.items():
        require(len(v)==128==len(ref) and {q['case']for q in v}==ref,'identity')
        stats=[sum(q[k] for q in v)for k in ('action','fields','exact')]
        print('|',m,'|',' | '.join(map(str,stats+[len(hit[m]-hit['near']),len(hit['near']-hit[m])])),'|')
    for m in ('near','eight'):
        print(f"\nSubject gained {len(hit['subject']-hit[m])} and lost {len(hit[m]-hit['subject'])} against {m}.")
    cost(prev,['near','shared'])
    cost(log,MODES)
    print(f"\nTwo new policies {log[-1]['seconds']:.2f} s, peak {log[-1]['peak_kib']:,} KiB. "
          "The extra feature capture and retrieval above are excluded from generator timings. "
          "Every factual logit and full checkpoint check matched.")


if __name__=='__main__':
    if len(sys.argv)==1:describe()
    else:report(sys.argv[1])
