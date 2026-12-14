"""Synthetic records only. No answers read, model inference or measured costs."""
import sys
from copy import deepcopy
from pathlib import Path
import unittest

HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE.parent/x) for x in ('slot_calls','speech_tasks')]
import audit16 as a


def mock_registry():
    origin=['0'*64]*3
    changes={}
    req=a.read(a.RESULTS)
    d=dict(threads=6,vector_bits=512,words=a.WORDS,stored=2*a.WORDS,adapter_bytes=4*258048,
           nearest_bf16_misses={tag:0 for tag in a.MASKS[1:]},preparation_ns=1000)
    for arm in ('embedded','index'):
        separate=arm=='index'
        records={}
        for mask in a.MASKS:
            entry=dict(bits=[int(bool(mask) and separate)]*6,flat=origin,
                       root=a.pin(mask)*3+(a.pin('index'+mask) if separate else '00'*32))
            if mask:entry.update(proof_ns=50,margin=[2850]*6)
            records[mask]=entry
        d[arm]=dict(images=records,proof_ns=1500,mode=arm,rehearse_ns=1500,
                    registry_digests=2048,index_reserved=196704 if separate else 0,
                    leaf_bytes=6912,root_bytes=128,margin_bytes=24,peak_used_bits=6 if separate else 0,
                    scratch_per_thread=64000,registration_per_thread=260000)
        p=''
        moves=[]
        for c in req['switches']:
            moves.append(dict(source=p,destination=c,hash=records[c]['root'],ns=1200,wall_ns=1400))
            p=c
        changes[arm]=moves
    return d,origin,req,changes


def invoke():
    plan=a.read(a.RESULTS)
    job=plan['jobs'][0]
    task=job['task']
    ref=plan['schedule'][task][job['prompt']][job['group']]
    keys=ref['keys']
    rows={k:dict(n=2,ended=True) for k in keys}
    work=dict(keys=keys,nodes=ref['nodes'],prefix=ref['prefix'],inputs=ref['stored'],
              cap=job['limit'],first_logits=a.pin(1),output_ids=a.pin(2),emitted=len(keys)*2,
              elapsed=[[len(keys),.1]],seconds=.25,prefill_s=.12,decode_s=.13,cache_bytes=128)
    q=dict(on=dict(ns=15,edit=None),off=dict(ns=18,edit=None),job=job,elapsed_ns=300000033,generate_ns=300000000,
           projection=dict(steps=2,calls=14,nodes=work['nodes']+len(keys),packed=0,seconds=.023),work=work)
    return q,job,ref,rows,{}


class Audit(unittest.TestCase):
    def test_flow(self):
        d,base,order,hist=mock_registry()
        self.assertEqual(a.check_registry(d,base,order,hist)['index']['peel']['n'],6)
        seq=hist['embedded']
        # Equal to 20 is a miss. Never delete a cold or late observation.
        seq[7]['wall_ns']=20_000_000
        self.assertFalse(a.check_registry(d,base,order,hist)['embedded']['under20'])
        k=next(j for j,q in enumerate(seq) if q['source']=='HMP' and q['destination']=='MP')
        old=seq[k].copy()
        for attr,bad in [('hash',d['embedded']['images']['HMP']['root']),('source','M'),('wall_ns',1)]:
            seq[k][attr]=bad
            with self.assertRaises(ValueError):a.check_registry(d,base,order,hist)
            seq[k]=old.copy()
        seq.pop()
        with self.assertRaises(ValueError):a.check_registry(d,base,order,hist)

    def test_invocations(self):
        args=invoke()
        a.invoke(*args)
        for where,key,value in [('projection','calls',13),('projection','nodes',10),
                                 ('work','elapsed',[[7,.1]]),('work','inputs','0'*64),
                                 ('work','decode_s',.02),('off','edit',{'ns':1})]:
            changed=deepcopy(args)
            changed[0][where][key]=value
            with self.assertRaises(ValueError):a.invoke(*changed)
        one=next(iter(args[3]))
        args[3][one]['ended']=False
        with self.assertRaises(ValueError):a.invoke(*args)
        del args[3][one]
        with self.assertRaises(KeyError):a.invoke(*args)

    def test_counterfactual(self):
        initial=a.read(HERE/'../generation/functions-run/base.json')['facts']
        modified=deepcopy(initial)
        for j in (2,3):
            modified['yes'][j],modified['no'][j]=modified['no'][j],modified['yes'][j]
            modified['top'][j]=a.a.YES if modified['yes'][j]>modified['no'][j] else a.a.NO
        contrast=a.retain(initial,modified)
        self.assertEqual((contrast['binary'],contrast['lost_binary']),(15,[3]))
        x={k:dict(correct=6 if k!='base' else 4) for k in a.METHODS}
        retain={k:dict(lost_binary=[]) for k in x}
        def decide(prev=True):return a.qualifies({'H':x},{'H':retain},{'H':dict(eligible=prev)})['H']['eligible']
        self.assertTrue(decide())
        self.assertFalse(decide(False))
        x['index']['correct']=5
        self.assertTrue(decide())
        x['index']['correct']=4
        self.assertFalse(decide())
        x['index']['correct']=6
        for arm in a.METHODS[1:]:
            retain[arm]=contrast
            self.assertFalse(decide())
            retain[arm]=dict(lost_binary=[])

    def test_operator_count(self):
        job=invoke()[0]
        for tag in a.MASKS[1:]:
            for arm in ('fused','library'):
                p=64512*(4*len(tag)-3*int('H' in tag)) if len(tag)>1 else 0
                job['projection']['packed']=p
                self.assertEqual(a.check_cycle(job,tag,arm,{}),33)
                job['projection']['packed']=p+4
                with self.assertRaises(ValueError):a.check_cycle(job,tag,arm,{})

    def test_digest_chronology(self):
        d,base,plan,flow=mock_registry()
        events=[]
        def put(event,**kw):events.append(dict(event=event,rss=1,**kw))
        put('live',site_bytes=2*a.WORDS,full=a.a.ROOT)
        put('registered',proof=a.pin(d))
        for name in ('embedded','index'):put('motion',mode=name,n=100)
        panels=[]
        for tag in a.MASKS[1:]:
            panels.append(dict(mask=tag))
            put('active-probes',mask=tag,hash=a.pin(panels[-1]))
        for i in range(120):put('request',step=i,ns=150)
        put('end',full=a.a.ROOT,elapsed=25000)
        args=(events,dict(elapsed_ns=2000),dict(ns=25000,peak_kib=5),d,panels)
        self.assertEqual(len(a.trace(*args)),120)
        panels[6]['extra']=1
        with self.assertRaises(ValueError):a.trace(*args)
        del panels[6]['extra']
        events[-3],events[-2]=events[-2],events[-3]
        with self.assertRaises(ValueError):a.trace(*args)


if __name__=='__main__':unittest.main()
