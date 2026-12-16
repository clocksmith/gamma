"""Independent, offline comparison using the public question and token receipts."""
from hashlib import sha256
import json
import sys
from recount import RAW, HERE, ST14, require, read, digest, base, logits
from triples import parse


def pin(data):
    return sha256(json.dumps(data,separators=(',',':'),sort_keys=True).encode()).hexdigest()


def report(label):
    events=list(map(json.loads,(RAW/(label+'.jsonl')).read_text().splitlines()))
    def one(event,arm=None):
        q,=[r for r in events if r['event']==event and r.get('arm')==arm]
        return q
    plan=one('plan')
    require(plan['stop']==200010 and plan['questions']==digest(HERE/'triples.inputs'),'questions')
    seeds={'ordinary':logits}
    for name,source,key,file in [('fresh','breadth01','attention1',RAW/'breadth01_attention1.bin'),
                                  ('timed','visits01','e101',ST14/'task_packets/rank1.bin')]:
        seeds[name]=next(e['sha'] for e in map(json.loads,(RAW/(source+'.jsonl')).read_text().splitlines())
                         if e['event']=='active' and e['arm']==key)
        require(plan[name]==digest(file),'program')
    require(one('runtime')['threads']==6 and one('open')['model']==base and one('open')['logits']==logits,'model')
    require(one('complete')==events[-1] and events[-1]['peak']<52*2**20 and events[-1]['seconds']<3300,'caps')
    targets=read(HERE/'triples.targets')
    require(targets.keys()==read(HERE/'triples.inputs').keys() and len(targets)==48,'targets')
    supported=[]
    for origin in ('base','fresh'):
        labels=['resident01_tailuniform' if origin==n=='fresh' else 'transfer01_'+origin+n
                for n in ('shots','timed','fresh')]
        if all(read(RAW/(k+'.score.json'))['totals']['pass_native']==16 for k in labels):supported.append(origin)
    bank='base' if 'base' in supported else 'fresh'
    support=RAW/('transfer01_plain.bin' if bank=='base' else 'resident01_uniform.bin')
    require(plan['profile']==digest(support),'bank')
    print('# Do the later answers survive?')
    print(f'\nCalibration {bank}. Counts require a complete triple and termination unless a column names a single slot.')
    print('\n| Active program | During answer | Facts /15 | Known /16 | New /32 | All /48 | Well formed | Slots 2–3 /96 |')
    print('|---|---|---:|---:|---:|---:|---:|---:|')
    scored={}
    changes=[]
    inputs=None
    for name,ref in seeds.items():
        heads=None
        for policy in ('full','half','six'):
            arm=name+'_'+policy
            active=one('active',arm)
            undo=one('restored',arm)
            require((active['kept'],active['sha'])==(15,ref),'protected')
            require((undo['model'],undo['sha'])==(base,logits),'restore')
            rows=[e for e in events if e['event']=='batch' and e['arm']==arm]
            require([r['index'] for r in rows]==list(range(len(rows))),'batches')
            current=[(r['inputs'],r['nodes'],r['prefix'],sorted(r['output'])) for r in rows]
            if inputs is None:inputs=current
            require(inputs==current,'prompts')
            first=[r['first_logits'] for r in rows]
            if heads is None:heads=first
            require(first==heads,'first scores')
            results={}
            for r in rows:
                token={k:y['ids'] for k,y in r['output'].items()}
                require(r['output_ids']==pin(token) and sum(map(len,token.values()))==r['emitted'],'tokens')
                for k,v in r['output'].items():
                    ids=v['ids']
                    end=ids[-1]==plan['stop']
                    require(k not in results and len(ids)<=16 and plan['stop'] not in ids[:-1]
                            and (end or len(ids)==16),'sequence')
                    results[k]=(parse(v['text'],end),ids)
            require(results.keys()==targets.keys(),'cases')
            q=one('closed',arm)
            n=48*sum(len(ids)-1 for _,ids in results.values())
            require(n==q['tail'] and q['steps']%48==0 and 0<n<=q['rows'] and
                    q['narrow']==(n//4 if policy=='six' else 0) and
                    0<=q['rejected']<=(8*n if policy=='half' else 0),'scope')
            solved={k for k,(ans,ids) in results.items() if ans==targets[k]}
            late={(k,i) for k,(ans,ids) in results.items() for i in (1,2) if ans and ans[i]==targets[k][i]}
            raw={k:ids for k,(_,ids) in results.items()}
            scored[arm]=(solved,late,raw)
            old=sum(k.startswith('known') for k in solved)
            valid=sum(bool(ans) for ans,_ in results.values())
            print(f'| {name} | {policy} | 15 | {old} | {len(solved)-old} | {len(solved)} | {valid} | {len(late)} |')
            for control in dict.fromkeys((name+'_full','ordinary_full')):
                if control==arm:continue
                s,t,u=scored[control]
                if control==name+'_full':
                    require(all(raw[k][0]==u[k][0] for k in raw),'first decisions')
                changes.append((arm,control,len(solved-s),s-solved,len(late-t),len(t-late),sum(raw[k]!=u[k] for k in raw)))
    print('\n| Arm | Reference | Won | Lost | Later slots won | Later slots lost | Changed | First lost triple |')
    print('|---|---|---:|---:|---:|---:|---:|---|')
    for a,c,g,l,u,v,h in changes:
        print(f'| {a} | {c} | {g} | {len(l)} | {u} | {v} | {h} | {min(l,default="–")} |')
    print(f"\nThe 16 known triples reuse the same 16 facts. The 32 new triples use generated examples. Wall {events[-1]['seconds']:.1f} s.")


if __name__=='__main__':
    report(sys.argv[1])
