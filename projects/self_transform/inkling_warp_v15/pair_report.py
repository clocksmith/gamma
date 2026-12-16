"""Public counts. Reference labels and all request text stay on the grader."""
import sys
from desk_report import verified,cost
from desks import DESKS
from recount import require,base,logits
from choice_report import SCHEMA
from calls_report import INPUTS
from trials_report import grades
from assistant_controls import combined


def score(label):
    parent,trial=grades('usual01')
    near={r['case']:r for r in trial['near']['items']}
    sources={x['arm']:x['output'] for x in parent if x['event']=='decode'}
    modes=['name','phrase']
    arms=[d+'_'+modes[(i+j)%2] for i,d in enumerate(DESKS) for j in range(2)]
    logs,items=verified(label,arms)
    def events(k):return [q for q in logs if q['event']==k]
    lib,=events('library')
    require(lib['raw']==22204 and lib['text_bytes']==939 and lib['size']+971<=16384 and
            lib['inputs']==INPUTS and lib['schema']==SCHEMA and logs[-1]['seconds']<6600,'support')
    for s in ('condition','active','decode','restored'):
        require([q['arm'] for q in events(s)]==arms,'selection')
    desks,ordinary=combined()
    sets={'near':near}
    for i,arm in enumerate(arms):
        d,m=arm.split('_')
        earlier=events('condition')[i]
        require(earlier['parent']==sources[d+'_near'] and earlier['choices']==events('condition')[i^1]['choices'],'parent')
        f=events('active')[i]
        r=events('restored')[i]
        require(f['kept']==15 and f['sha']==r['sha']==logits and
                r['model']==(base if i%2==1 else None),'recovery')
        a=sets.setdefault(m,{})
        require({x['case'] for x in items[arm]}=={k for k in desks if desks[k]==d},'allocation')
        for q in items[arm]:
            k=q['case']
            require(k not in a and q['action']==near[k]['action'] and q['valid'] and q['ended'] and
                    q['fields']==(q['values'] and q['roles']),'scores')
            a[k]=q
    require(all(len(m)==128 for m in sets.values()),'cases')
    return logs,sets,parent,lib,ordinary


def table(label):
    logs,data,parent,lib,ordinary=score(label)
    print('# Reuse the chosen action and ask for its arguments again\n')
    print('| Method | Action | Count | Roles | Values | Fields | Complete | Gain vs 67 | Loss vs 67 |')
    print('|---|---:|---:|---:|---:|---:|---:|---:|---:|')
    ref=ordinary['near'][0]&ordinary['block6-linked'][1]
    sets={}
    for k,r in data.items():
        sets[k]={q for q in r if r[q]['exact']}
        totals=[sum(x[u] for x in r.values()) for u in ['action','arity','roles','values','fields','exact']]
        print('|',k,'|',' | '.join(map(str,totals+[len(sets[k]-ref),len(ref-sets[k])])),'|')
    print('\n| Method | Compared to | Fixed | Broke | Same whole answer |')
    print('|---|---|---:|---:|---:|')
    for a,b in [('name','near'),('phrase','near'),('phrase','name')]:
        print('|',a,'|',b,'|',len(sets[a]-sets[b]),'|',len(sets[b]-sets[a]),'|',
              sum(data[a][i]['answer']==data[b][i]['answer'] for i in data[a]),'|')
    print(f"\nUnion with the answers known in advance {len(set.union(*sets.values()))}/128.")
    print(f"Compressed data {lib['size']:,} B plus {lib['text_bytes']} B schema and 32 B digest.")
    print('\n## First pass charged once per order')
    cost(parent,['near'])
    print('\n## Additional work by order')
    cost(logs,['name','phrase'])
    print(f"\nSecond-pass study {logs[-1]['seconds']:.2f} s, peak {logs[-1]['peak_kib']:,} KiB.")


if __name__=='__main__':
    table(sys.argv[1])
