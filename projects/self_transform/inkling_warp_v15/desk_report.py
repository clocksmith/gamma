"""Recount complete calls and what an oracle could cover from existing outputs."""
import sys
from desks import DESKS, METHODS
from desk_index import NAMES
from recount import RAW, read, require, base, logits
import json


def verified(label,arms):
    events=[json.loads(x) for x in (RAW/(label+'.jsonl')).read_bytes().splitlines()]
    results=read(RAW/(label+'.score.json'))
    grade={r['arm']:r for r in results}
    receipts={q['arm']:q for q in events if q['event']=='decode'}
    order=[q['arm'] for q in events if q['event']=='decode']
    def one(event):
        v,=[r for r in events if r['event']==event]
        return v
    require(one('runtime')['threads']==6 and one('complete')==events[-1],'runtime')
    require((one('open')['model'],one('open')['logits'])==(base,logits),'checkpoint')
    require(len(order)==len(set(arms))==len(results) and set(grade)==set(order)==set(arms),'coverage')
    require(max(e.get('peak_kib',0) for e in events)<52*2**20,'memory')
    for a in arms:
        r=receipts[a]
        g=grade[a]
        require(g['output']==r['output'] and r['count']==len(g['grade']),'output')
        require(all(v['exact']==(v['action'] and v['fields']) and
                    (not v['fields'] or v['valid']) and (not v['valid'] or v['ended'])
                    for v in g['grade']),'semantics')
        b=[q for q in events if q['event']=='batch' and q['arm']==a]
        require([q['index'] for q in b]==list(range(len(b))) and
                sum(q['items'] for q in b)==r['count'] and max(q['cache_bytes'] for q in b)==r['peak_cache']
                and all(0<q['nodes']<=min(880,q['prefix']) and 0<q['items']<=8 and
                        q['items']<=q['emitted']<=q['items']*48 for q in b),'batch')
    return events,{k:v['grade'] for k,v in grade.items()}


def ordinary(d):
    obj=read(RAW/'desk-text.json')
    return [{v['id'] for v in r['outputs'] if v['desk']==d and v[k]} for r in obj['rows'] for k in NAMES]


def cost(events,methods):
    print('\n| Method | Input tokens | Prefill nodes | Generated | Prefill s | Decode s | Peak cache B |')
    print('|---|---:|---:|---:|---:|---:|---:|')
    for m in methods:
        rows=[r for r in events if r['event']=='batch' and r['arm'].endswith('_'+m)]
        def total(k):return sum(q[k] for q in rows)
        print(f"| {m} | {total('prefix'):,} | {total('nodes'):,} | {total('emitted'):,} |"
              f" {total('prefill_s'):.2f} | {total('decode_s'):.2f} | {max(q['cache_bytes'] for q in rows):,} |")


def report(label):
    arms=[d+'_'+METHODS[(i+j)%3] for i,d in enumerate(DESKS) for j in range(3)]
    events,g=verified(label,arms)
    require([q['arm'] for q in events if q['event']=='decode']==arms and
            events[-1]['count']==18 and events[-1]['seconds']<115*60,'order')
    restored=[q for q in events if q['event']=='restored']
    require(len(restored)==18 and all(q['arm']==arms[i] and q['sha']==logits and
            q['model']==(base if i%3==2 else None) for i,q in enumerate(restored)),'restoration')
    study,=[q for q in events if q['event']=='study']
    require(study['inputs']=='115e656fc05a1a4bdc4c7fdf1ea4173b2a0fa6ef2e95ec32554cbd71ac6dff54' and
            study['desks']==list(DESKS) and study['arms']==list(METHODS),'study')
    print('# Prompt and retrieval coverage on 128 open requests\n')
    print('| Desk | Cases | Catalog | Atlas | Near | Best per desk | Any prompt | Best text | Any method |')
    print('|---|---:|---:|---:|---:|---:|---:|---:|---:|')
    stats=[]
    solved=0
    seen=set()
    for d,ops in DESKS.items():
        n=4*len(ops.split())
        ids={r['id'] for r in read(RAW/'desk-text.json')['rows'][0]['outputs'] if r['desk']==d}
        require(len(ids)==n and ids.isdisjoint(seen),'test identities')
        seen.update(ids)
        answers=[]
        for m in METHODS:
            values=g[d+'_'+m]
            require(len(values)==n and {v['case'] for v in values}==ids,'matched')
            answers.append({v['case'] for v in values if v['exact']})
        text=ordinary(d)
        best=max(map(len,answers))
        solved+=5*best>=4*n
        v=[n,*map(len,answers),best,len(set.union(*answers)),max(map(len,text)),len(set.union(*answers,*text))]
        stats.append(v)
        print('|',d,'|',' | '.join(map(str,v)),'|')
    print('| all |',' | '.join(str(sum(x)) for x in zip(*stats)),'|')
    print(f'\nDesks reaching 80% with a single prompt policy chosen in hindsight: {solved}/6.')
    print('\n| Method | Exact | Action | Ordered fields | Parses | Ended | Action right but call wrong |')
    print('|---|---:|---:|---:|---:|---:|---:|')
    for m in METHODS:
        values=[v for d in DESKS for v in g[d+'_'+m]]
        counts=[sum(v[k] for v in values) for k in ('exact','action','fields','valid','ended')]
        print('|',m,'|',' | '.join(map(str,counts)),'|',counts[1]-counts[0],'|')
    cost(events,METHODS)
    print(f"\nWall time {events[-1]['seconds']:.1f} s. Peak RSS {events[-1]['peak_kib']:,} KiB.")
    print('\nBest per desk and best text use hindsight at the desk level. Any prompt and any method use hindsight '
          'for each request. Any method includes all six text predictions. Timings describe this run only.')


if __name__=='__main__':
    report(sys.argv[1])
