"""Require stable output-only specialization across three independent groupings."""
from hashlib import sha256
import json
import math
import sys
from recount import RAW,ST14,base,logits,score,read,require


def events(label):
    return list(map(json.loads,(RAW/(label+'.jsonl')).read_text().splitlines()))


def report(first,label):
    early=events(first)
    recent=events(label)
    records=[q for q in early if q.get('arm')=='now']
    require(recent[0]==early[0] and recent[-1]['event']=='complete' and
            recent[-1]['seconds']<2100 and recent[-1]['peak_kib']<52*2**20,'runtime')
    trace,=[q for q in early if q['event']=='captured']
    validation,=[q for q in recent if q['event']=='validation_set']
    require(all(validation[k]==v for k,v in trace['batches'][-1].items()),'validation')
    require(all((q['model'],q.get('logits',q.get('sha')))==(base,logits)
                for q in recent if q['event'] in ('open','restored')),'model')
    cap=[j for j,r in enumerate(recent) if r['event']=='captured']
    require(len(cap)==2 and recent[cap[0]]['order']!=recent[cap[1]]['order'] and
            recent[cap[0]]['examples']==recent[cap[1]]['examples'],'regroup')
    require([q['arm'] for q in recent if q['event']=='restored']==
            ['order1capture','order1','order2capture','order2'],'recovery')
    print('# Grouping sensitivity of the terminal readout')
    print('\n| Order | Native /16 | With translator | Facts /15 | Gained | Lost | Texts changed |')
    print('|---|---:|---:|---:|---:|---:|---:|')
    ref=read(ST14/'receipts/direct_rank1.score.json')
    wins=[]
    ok=True
    starts=[]
    for name,prefix,rows in (('now',first,records),('order1',label,recent[cap[0]:cap[1]]),
                               ('order2',label,recent[cap[1]:])):
        def one(k,arm=None):
            val,=[q for q in rows if q['event']==k and (arm is None or q.get('arm')==arm)]
            return val
        u=[q for q in rows if q['event']=='update']
        v=[q for q in rows if q['event']=='validation']
        require(len(u)==32 and [q['step'] for q in u]==list(range(1,33)) and
                [q['step'] for q in v]==[8,16,24,32] and
                all(math.isfinite(q['loss']) and q['loss']>=0 for q in u+v),'training')
        starts.append((u[0]['packet'],[q['batch'] for q in u]))
        chosen=one('selected')
        blob=(RAW/(prefix+'_'+name+'.bin')).read_bytes()
        require(one('adjoint')['relative']<.0001 and len(blob)==chosen['bytes']==13876 and
                sha256(blob).hexdigest()==chosen['packet'] and sha256(blob[:-32]).digest()==blob[-32:] and
                (chosen['loss'],chosen['step'],chosen['packet'])==
                min((r['loss'],r['step'],r['packet']) for r in v),'program')
        if name!='now':
            require(one('active')['packet']==chosen['packet'] and len(one('captured')['batches'])==4,'usage')
        out=score(prefix,one,name,ref)
        wins.append({k for k,v in out['items'].items() if v['pass_native']})
        ok&=one('active')['kept']==15
    require(all(s==starts[0] for s in starts),'initialization and epoch shuffles')
    sizes=list(map(len,wins))
    width=max(sizes)-min(sizes)
    print(f'\nRange {width}, intersection {len(set.intersection(*wins))}/16, union {len(set.union(*wins))}/16.')
    print('Passes the stability screen.' if ok and min(sizes)>=12 and width<=2 else 'Stop this family for selection.')
    print(f"Additional worker time {recent[-1]['seconds']:.1f} s.")


if __name__=='__main__':
    report(*sys.argv[1:])
