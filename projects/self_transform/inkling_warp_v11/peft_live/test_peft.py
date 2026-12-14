"""Small synthetic tests. No remote access or checkpoint."""
from pathlib import Path
import hashlib,json,struct,tempfile,unittest
from types import SimpleNamespace
import torch as t
import compare,public_data as data,peft_grid as grid,peft_session as live,peft_score as check

META=Path('.') if Path('pins.json').exists() else Path('../peft_check')
CPU=Path('cpu.py') if Path('cpu.py').exists() else Path('../../inkling_cpu_v1/cpu.py')
def tiny(count=3):
    shapes={(i,'self_attn.q_proj.linear.weight'):(3 if i!=1 else 201,5) for i in range(count)}
    m=SimpleNamespace(d={},layers=[{} for _ in range(count)])
    for (i,name),shape in shapes.items():
        m.layers[i][name]=m.d[f'model.layers.{i}.'+name]=t.rand(*shape)*.2-.1
    return grid.Lattice(m,shapes),shapes

def columns(shapes,r=16):
    return {key:(t.randn(r,w)*.01,t.randn(h,r)*.01) for key,(h,w) in shapes.items()}

class Probe(unittest.TestCase):
    def setUp(self):
        t.set_num_threads(2)
        t.manual_seed(544)
        t.set_grad_enabled(False)

    def test_graph(self):
        raw=CPU.read_text()
        start=raw.index('        attn = (heads *')
        end=raw.index('        a = conv(attn,',start)
        raw=raw[:start]+'        key=heads * (q @ att("o_proj.gate_proj.weight").T).sigmoid()\n        attn=key@att("o_proj.linear.weight").T\n'+raw[end:]
        result=live.block_source(raw)
        compile(result,'instrumented','exec')
        self.assertEqual(result.count('self.attention.read('),7)
        self.assertNotIn(').T', ''.join(l for l in result.splitlines() if '@ att(' in l))
        with self.assertRaises(ValueError):
            live.block_source(raw.replace('q @ att("sink_proj','q @  att("sink_proj'))

    def test_roster(self):
        rows=data.roster(META)
        expected=data.union(rows)
        self.assertEqual(len(expected),176)
        self.assertEqual(set(k for j,k in expected),{'self_attn.'+n+'.weight' for n in live.NAMES})
        self.assertEqual(sum(r['mapped'] for p,r in rows[:9]),940)
        for p,row in rows[9:]:
            with self.assertRaises(ValueError):
                data.read_public(p,row,None)

    def test_provenance(self):
        for dtype,typ in (('BF16',t.bfloat16),('F32',t.float32)):
            cfg=json.dumps({'peft_type':'LORA','r':16,'lora_alpha':32,'bias':'none'}).encode()
            key='self_attn.q_proj.linear'
            base={'model.layers.5.'+key+'.weight':{'shape':[3,5],'dtype':'BF16'}}
            raw=bytearray()
            rows={}
            name='base_model.model.model.language_model.layers.5.'+key
            orig=columns({(5,key+'.weight'):(3,5)})[5,key+'.weight']
            for tag,a in zip('AB',orig):
                offset=len(raw)
                raw.extend(memoryview(a.to(typ).view(t.uint8).numpy()).cast('B'))
                rows[name+'.lora_'+tag+'.weight']=dict(shape=list(a.shape),dtype=dtype,data_offsets=[offset,len(raw)])
            desc=json.dumps(rows).encode()
            blob=bytearray(struct.pack('<Q',len(desc))+desc+raw)
            p=dict(name='test',commit='0'*40,files={data.BLOB:dict(size=len(blob),sha256=data.digest(blob))})
            row=compare.summarize(p,cfg,desc,base)
            info=data.validate(p,row,base,cfg,blob)
            for exp,got in zip(orig,info[5,key+'.weight'],strict=True):
                self.assertTrue(t.equal(exp.to(typ).float(),got))
            blob[-1]^=32
            with self.assertRaises(ValueError):
                data.validate(p,row,base,cfg,blob)
            with self.assertRaises(ValueError):
                data.validate(p,row,base,b'{}',blob)

    def test_code(self):
        for rank in [16,32,64]:
            st,shapes=tiny()
            f=columns(shapes,rank)
            root=st.initial['root']
            packed=grid.encode(f,2,st.scale,root)
            code=grid.decode(packed,shapes,rank,root)
            self.assertEqual(len(packed),72+sum(10+len(k[1])+rank*(h+w+4) for k,(h,w) in shapes.items()))
            for bad in (packed[:-3],bytes([packed[0]^1])+packed[1:],packed+bytes(1)):
                with self.assertRaises(ValueError):
                    grid.decode(bad,shapes,rank,root)
            with self.assertRaises(ValueError):
                grid.decode(packed,shapes,rank,'e'*64)
            for k,(u,v,m) in code.items():
                sums=(u.long()*m.long())@v.long()
                expected=((sums.abs()+(1<<21))//(1<<22))*sums.sign()
                self.assertTrue(t.equal(grid.tile_int(code[k],slice(None)),expected))
                a,b=grid.floating(code,st.scale)[k]
                self.assertTrue(t.allclose(b@a,(sums.double()*2.**-22*st.scale[k]).float(),atol=1e-8,rtol=1e-5))
            self.assertEqual(grid.tile_int((t.tensor([[1],[-1]],dtype=t.int8),
                                      t.ones((1,1),dtype=t.int8),t.tensor([2**21])),slice(None)).tolist(),[[1],[-1]])
            records=grid.distances(f,2,code,st.scale)
            fields,_=check.metric({f'model.layers.{i}.'+k:s for (i,k),s in shapes.items()},records)
            for arm,v,g in [('direct',f,2),('compact',code,None)]:
                for sign in (1,-1):
                    out=st.move(v,g,sign,'test')
                    out.update(decode_s=0.,total_s=out['check_s']+out['preflight_s']+out['commit_s'])
                    self.assertEqual(out['overflows'],0)
                    check.checked_move(out,st.ledger,st.initial,fields,arm,sign==-1)
                self.assertEqual(st.snapshot()[0],st.initial)
                out['state']['codes'][next(iter(out['state']['codes']))]='0'*64
                with self.assertRaises(ValueError):
                    check.audit(out['state'],st.ledger)

    def test_no_partial_commit(self):
        st,shapes=tiny()
        f=columns(shapes)
        a,b=list(f.values())[-1]
        a.fill_(1.)
        b.fill_(.5)
        for values,gain in ((f,2.),(grid.decode(grid.encode(f,2,st.scale,st.initial['root']),shapes,16,st.initial['root']),None)):
            result=st.move(values,gain,1,'reject')
            self.assertTrue(result['overflows']>0)
            self.assertEqual(st.initial,st.snapshot()[0])
        with self.assertRaises(ValueError):
            st.move(f,2,-1,'reject')

    def test_unmerged(self):
        st,shapes=tiny()
        a=live.Attention(st)
        a.overlay=columns(shapes)
        a.gain=2.
        for key in shapes:
            x=t.randn(11,5)
            f,g=a.overlay[key]
            target=x@(st.q[key]*st.scale[key]+2.*(g@f)).T
            self.assertTrue(t.allclose(a.read(x,*key),target,atol=1e-6,rtol=1e-5))
        a.verify()
        a.read(x,*key)
        with self.assertRaises(ValueError):
            a.verify()

    def test_output(self):
        ref=t.randn(16,200058)
        z=ref.clone()
        z[0,1]=20.
        z[1,146946],z[1,145914]=[-2.,2.] if ref[1,146946]>ref[1,145914] else [2.,-2.]
        r=check.compare_logits(live.summary(z,ref),live.summary(ref,None),'q16')
        self.assertEqual(r['token_changes'],[0])
        self.assertEqual(r['decision_changes'],[1])

if __name__=='__main__':
    unittest.main()
