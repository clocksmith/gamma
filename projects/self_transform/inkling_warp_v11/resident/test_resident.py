"""Test the compiled kernel, quantized forward, independent state construction and reader."""
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import os,unittest,tempfile,json
import torch as t
import numpy as np
import score_stream as judge
import serving as s
import independent_fields as oracle
import lattice as l
import schedule as sched

class Verify(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        t.set_num_threads(1)
        t.manual_seed(331)
    def test_kernel(self):
        fn=s.native(os.environ['LIB'])
        for j in [1,2097152,2147483647]:
            # Include negative signs, remainders and half ties.
            q=t.arange(120,dtype=t.int16).reshape(12,10)
            m=t.tensor([j,0,j,j],dtype=t.int32)
            u=t.randint(-3,4,(12,4),dtype=t.int8)
            v=t.randint(-3,4,(4,10),dtype=t.int8)
            f=l.IntegerRank(u,v,m)
            def move(target,d,w):
                return fn(*[a.data_ptr() for a in [target,m,u,v]],12,10,d,w)
            expected=f.section(0,12)+q
            before=q.clone()
            self.assertEqual(move(q,1,0),0)
            self.assertTrue(t.equal(q,before))
            self.assertEqual(move(q,1,1),0)
            self.assertTrue(t.equal(q.long(),expected))
            self.assertEqual(move(q,-1,1),0)
            self.assertTrue(t.equal(q,before))
    @t.no_grad()
    def test_real_geometry(self):
        m=SimpleNamespace(layers={},d={})
        for i in s.SITES:
            m.layers[i]={s.WEIGHT:t.full((s.H,s.W),.25)}
            m.d[f'model.layers.{i}.'+s.WEIGHT]=m.layers[i][s.WEIGHT]
        scales={i:t.full((s.H,1),2.**-16) for i in s.SITES}
        q=t.full((s.H,s.W),16384,dtype=t.int16)
        qpin=l.sha(q,scales[17])
        params={i:(t.full((4,s.W),1./64),t.full((s.H,4),1./64)) for i in s.SITES}
        p=l.rank_packet(params,scales)
        f=oracle.packet(p,0,b''.join(bytes(l.view(z)) for i in s.SITES for z in params[i]),scales[17].numpy())
        self.assertEqual(int(f(0,2).min()),64)
        pins={'states':{'':dict(sha=[qpin]*2),'A':dict(sha=[l.sha(q+64,scales[17])]*2)},
              'packets':{'A':dict(packet_sha=l.sha(p))}}
        with patch.object(l,'Q16',(qpin,qpin)):
            engine=s.Serving(m,pins,os.environ['LIB'])
        engine.mode='merged'
        engine.supply={'A':p}
        engine.switch('','A')
        x=t.randn(7,s.W)
        for i in s.SITES:
            y=engine.read(x,i)
            ref=x@((q+64)*scales[i]).T
            t.testing.assert_close(y,ref,atol=5.e-5,rtol=1.e-5)
        engine.switch('A','')
        engine.close()
        self.assertEqual(engine.hashes(),(qpin,)*2)
        # Force the second site to overflow and check the first remains untouched.
        engine.q[23][-1,-1]=32767
        before=engine.hashes()
        with self.assertRaises(OverflowError):engine.mutate(p,1)
        self.assertEqual(engine.hashes(),before)
        with self.assertRaises(ValueError):engine.mutate(p[:-1],1)
        self.assertEqual(engine.hashes(),before)

    def test_concat(self):
        params={k:{s:(t.randn(4,14),t.randn(7,4)) for s in sched.SITES} for k in 'ABC'}
        x=t.randn(11,14)
        for dest in sched.STATES:
            joined=s.joined(params,dest)
            for site,(a,b) in joined.items():
                ref=sum((x@params[k][site][0].T)@params[k][site][1].T for k in dest)
                t.testing.assert_close((x@a.T)@b.T,ref,atol=3.e-5,rtol=1.e-4)
    def test_timeline(self):
        phases=sched.schedule()
        refs={k:[k]*2 for k in sched.STATES}
        panels={v:{'val':[dict(id=f'{k}{i}') for i in range(32)]} for k,v in sched.GROUPS.items()}
        manifest=[dict(group=g,id=row['id'],split='val',gold='NO') for g,o in panels.items() for row in o['val']]
        stay=[dict(id=str(i),gold='NO') for i in range(16)]
        events=[]
        def post(event,**kw):events.append(dict(rss_kib=32,event=event,**kw))
        post('loaded',threads=6)
        post('ready',base=refs[''],first=dict(margin=0),codes=28311552,scales=18432,tile=96*3072*4,seconds=1)
        for block in phases:
            for mode in block['arms']:
                post('mode',block=block['block'],arm=mode,load_ns=400)
                for e in block['events']:
                    k=e['query'];i=e['record']
                    post('call',arm=mode,block=block['block'],**e,uid=str(i) if k=='keep' else k+str(i),tokens=72,
                         call_ns=500,prepare_ns=450,margin=0.,pre_ns=2,write_ns=3,audit_ns=4,switch_ns=9,
                         sha=refs[e['dest'] if mode=='merged' else ''],charged_ns=9 if mode=='merged' else 5,
                         projection=[[s,50,5] for s in (17,17,17,23)])
        post('end',base=refs[''],last=dict(margin=0),seconds=40)
        got=judge.recount({},events,refs,panels,manifest,stay)
        self.assertTrue(got['latency_pass'])
        self.assertFalse(got['stream_pass'])
        self.assertEqual(got['statistics']['packed']['task']['n'],80)
        events[3]['sha']=['bogus']
        with self.assertRaises(ValueError):judge.recount({},events,refs,panels,manifest,stay)
if __name__=='__main__':unittest.main()
