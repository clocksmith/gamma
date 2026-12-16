"""Public comparisons on matched case IDs after the frozen host has graded the answers."""
from hashlib import sha256
import math
import struct
import sys
from assistant_controls import combined
from choice_report import SCHEMA
from calls_report import INPUTS
from desk_report import verified,cost
from desks import DESKS
from trials_report import solved
from recount import RAW,base,logits,require

KINDS=['standard','address','stages','regular']
SIZES=[13591,14807,15959,15319]
PINNED=['c5381bff79a72156a728b774759003a7b8c4d1d29cda62498682ffe52c57b113',
        '75f07a523329472f5c1cb0e1f7cc5c6ec8d235f0d569012be7c648968695f56e',
        'c610acf3fe15f4a4a65694ce5671f4688289d89c6d65a3bd1ac427ae118db888',
        '98f15364c9df1fb1d85b4adfc73f635021464543c01386a13a56113fa6c86066']


def audit(label):
    kind=next(s for s in KINDS if label.startswith(s))
    arms=[x+'_'+kind for x in DESKS]
    events,answer=verified(label,arms)
    def group(e):return [x for x in events if x['event']==e]
    def one(e):
        v,=group(e)
        return v
    q=one('data')
    require(q['schema']==SCHEMA and q['inputs']==INPUTS and q['seed']==151958 and q['arm']==kind and
            [q[k] for k in ('first','second','validation','pairs')]==PINNED,'data')
    rows=group('update')
    require([x['step'] for x in rows]==list(range(1,129)) and one('identity')['packet']==rows[0]['packet'],'training')
    for r in rows:
        require(0<r['grad']<math.inf and r['earlier_rows']>0 and r['changed_rows']>=r['n']>0 and
                0<=r['loss']<math.inf and -.0001<=r['kl']<math.inf and r['forwards']==1,'cost')
    trials=group('candidate')
    require([(c['step'],c['n'],c['copy']) for c in trials]==[(64,422,143),(128,422,143)],'validation')
    best=min(trials,key=lambda c:c['loss'])
    s=one('selected')
    program=(RAW/(label+'_'+kind+'.bin')).read_bytes()
    i=KINDS.index(kind)
    require(all(s[k]==best[k] for k in ('step','packet','loss')) and
            sha256(program).hexdigest()==s['packet'] and len(program)==SIZES[i]==s['bytes'] and
            sha256(program[:-32]).digest()==program[-32:] and sha256(program[12:951]).hexdigest()==SCHEMA,'stored')
    require(struct.unpack('<4sBBBBI',program[:12])==(b'PTR1',i,8 if i in [0,3] else 5,1 if i<2 else 4,48,939),'header')
    require(s['seconds']<6300 and events[-1]['seconds']<132*60,'time')
    require([(r['arm'],r['sha'],r['model']) for r in group('restored')]==[
            (k,logits,base) for k in ['training',*arms]],'rollback')
    require(all(r['packet']==s['packet'] and r['bytes']>0 for r in group('attached')),'material')
    for e in ('attached','active','decode','closed'):
        require([z['arm'] for z in group(e)]==arms,'order')
    require(all(r['earlier_rows']>0 and r['changed_rows']>0 and
                r['forwards']>1 for r in group('closed')),'prefix')
    facts=group('active')
    require(all(q['kept']==15-len(q['lost']) and q['sha']==facts[0]['sha'] for q in facts),'facts')
    items=[t for group in answer.values() for t in group]
    require(len(items)==128 and all(q['valid'] and q['ended'] and q['fields']==(q['roles'] and q['values'])
                                    for q in items),'valid')
    return kind,dict(items=items,facts=[q['kept'] for q in facts]),events


def table(labels):
    d,m=combined()
    ref=m['near'][0]&m['block6-linked'][1]
    print('# Invocation-time attention corrections\n')
    print('| Arm | Program B | Step | Loss | Action | Count | Value list | Roles | Complete | Won | Lost | Facts |')
    print('|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|')
    bank={}
    for label in labels:
        k,r,events=audit(label)
        sel,=[q for q in events if q['event']=='selected']
        keys=solved(r)
        require({q['case'] for q in r['items']}==d.keys(),'requests')
        counts=[sum(q[name] for q in r['items']) for name in ('action','arity','values','roles','exact')]
        cells=[k,sel['bytes'],sel['step'],f"{sel['loss']:.5f}",*counts,len(keys-ref),len(ref-keys),min(r['facts'])]
        print('|',' | '.join(map(str,cells)),'|')
        bank[k]=(r,events)
    print('\nWins and losses compare with the original 67-call combination. Facts have a maximum of 15.\n')
    print('| Method |',' | '.join(DESKS),'|')
    print('|---|'+'---:|'*len(DESKS))
    for k,(r,events) in bank.items():
        print('|',k,'|',' | '.join(str(sum(d[x]==s for x in solved(r))) for s in DESKS),'|')
    for k,(r,events) in bank.items():
        cost(events,[k])
        print(f"\n{k} wall {events[-1]['seconds']:.2f} s, peak {events[-1]['peak_kib']:,} KiB.")
    if len(bank)>=2:
        a,b=list(bank)[:2]
        left,right=solved(bank[a][0]),solved(bank[b][0])
        print(f"\n{a} vs {b} gains {len(left-right)} and loses {len(right-left)}.")


if __name__=='__main__':
    table(sys.argv[1:])
