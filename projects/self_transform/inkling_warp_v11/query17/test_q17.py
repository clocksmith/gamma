"""Test the real query graph on generated tensors, plus the two integer orientations."""
from types import SimpleNamespace
from pathlib import Path
import math,ast,textwrap,time,unittest
import torch as t
import q17_integer as I
import q17_graph as G
from lattice import sha
import train
from q17_score import check_packet

def fixture():
    # Reuse only source construction and full-size random attention weights.
    path=Path('fixture_23.py') if Path('fixture_23.py').exists() else Path('../query/smoke_query.py')
    raw=path.read_text()
    ns=dict(t=t,Path=Path,SimpleNamespace=SimpleNamespace,w=G,qr=SimpleNamespace(SITE=G.QNAME))
    funcs=[node for node in ast.parse(raw).body if isinstance(node,ast.FunctionDef) and node.name in ('load_file','source','model')]
    exec(compile(ast.Module(body=funcs,type_ignores=[]),'fixture_23','exec'),ns)
    api,Paths=ns['source']()
    api.guard=lambda *_:None
    api.time=time
    m=ns['model'](api)
    u=m.layers[17]=m.layers[23].copy()
    u[G.QNAME]=t.randn(3072,2304)/48
    u[G.SLOT[23]]=t.randn(2304,3072)/3072**.5
    for kind in ('q','k','v','mlp'):
        pre=kind+'_message_gate.'
        u[pre+'down_proj.weight']=t.randn(4,4608)/68
        for suffix in ('forget_gate_proj','message_gate_proj'):
            u[pre+suffix+'.weight']=t.randn(2304,4)/2.
    m.d.update({'model.embed_tokens.weight':t.randn(12,2304),
                'model.embed_tokens.embed_norm.weight':t.ones(2304),
                'model.message_input.qm_query':t.randn(12,2,2304),
                'model.message_input.kv_query':t.randn(12,2,2304)})
    # Keep the real three recurrent uses and final layer. Cheap stand-ins for other blocks.
    actual=m.block
    def shortcut(i,h,states,msg):
        if i in (17,23):return actual(i,h,states,msg)
        if i%6==0:states.append(h)
        return h*.97
    m.block=shortcut
    return m,Paths([[1,2,3,4],[1,2,3,5]])

class Test(unittest.TestCase):
    def setUp(self):
        t.set_num_threads(2)
        t.manual_seed(117194)
    def test_trace(self):
        m,p=fixture()
        for s,n in G.SLOT.items():m.layers[s][n].requires_grad_(True)
        z=train.forward(m,p,capture=True,taps=True)
        self.assertEqual([i for i,_,_ in m._taps],[17,17,17,23])
        cache=m._capture
        z.sum().backward()
        old={}
        for s,n in G.SLOT.items():
            w=m.layers[s][n]
            direct=sum(y.grad.T@x for i,x,y in m._taps if i==s)
            self.assertGreater(float(direct.norm()),0.)
            t.testing.assert_close(w.grad,direct,rtol=2e-4,atol=1e-5)
            old[s]=w.grad
            w.grad=None
        z2=train.forward(m,p,prefix=cache)
        z2.sum().backward()
        self.assertTrue(t.equal(z,z2))
        for s,n in G.SLOT.items():self.assertTrue(t.equal(m.layers[s][n].grad,old[s]))
        with t.no_grad():
            params={s:(.04*t.randn(4,w),.08*t.randn(h,4)) for s,(h,w) in G.DIMS.items()}
            alt=train.forward(m,p,params,prefix=cache)
            self.assertGreater(float((alt-z).abs().max()),1e-6)
            for s,n in G.SLOT.items():
                a,b=params[s]
                m.layers[s][n].addmm_(b,a)
            joint=train.forward(m,p)
            t.testing.assert_close(joint,alt,atol=2e-5,rtol=1.e-4)
    def test_packet(self):
        self.assertTrue(callable(G.initializer()))
        m=SimpleNamespace(d={},layers={})
        params={}
        q,scale={},{}
        for s,(h,w) in G.DIMS.items():
            q[s]=t.randint(-1000,1001,(h,w),dtype=t.int16)
            scale[s]=t.full((h,1),2**-16)
            # Factors produce +64 at every entry in either orientation.
            params[s]=(t.full((4,w),1/64),t.full((h,4),1/64))
            m.layers[s]={G.SLOT[s]:q[s]*scale[s]}
            m.d[f'model.layers.{s}.'+G.SLOT[s]]=m.layers[s][G.SLOT[s]]
        state=I.Pair(m,q,scale)
        raw=train.packed(params)
        packet=I.encode(G.read_fit(raw,sha(raw)),scale)
        self.assertEqual(len(packet),43104)
        check_packet(packet)
        with self.assertRaises(ValueError):check_packet(packet[:-1]+bytes([packet[-1]^1]))
        with self.assertRaises(ValueError):state.change(packet,True)
        with self.assertRaises(ValueError):state.change(packet[:-1])
        with self.assertRaises(ValueError):state.change(packet[:-1]+bytes([packet[-1]^1]))
        for s,field in I.decode(packet).items():
            self.assertTrue((field.section(0,3)==64).all())
        base=state.snapshot()
        state.change(packet)
        self.assertNotEqual(base,state.snapshot())
        with self.assertRaises(ValueError):state.change(packet)
        state.change(packet,True)
        self.assertEqual(base,state.snapshot())
        q[23][-1,-1]=32767
        m.layers[23][G.SLOT[23]][-1,-1]=32767*scale[23][-1,0]
        prior=state.snapshot()
        with self.assertRaises(OverflowError):state.change(packet)
        self.assertEqual(prior,state.snapshot())
        self.assertIsNone(state.active)

if __name__=='__main__':unittest.main()
