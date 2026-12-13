"""Real frozen v8 inputs only. VJP through the actual three passes and packed experts."""
from engine import *
from tokenizers import Tokenizer
import base64,os,time
root=Path(os.environ['MODEL'])
tok=Tokenizer.from_file(str(root/'tokenizer.json'))
m=Model(root)
src=json.load(open('cases.json'))
log=list(map(json.loads,open('raw1.jsonl')))
head_ids=next(x for x in map(json.loads,open('d1.jsonl')) if x['type']=='layout')
head=m.d['lm_head.weight'][[head_ids['Y'],head_ids['N']]].half().float()
anchors=[]
result={}
def unit(x):return x/x.norm()
def contrast(keys,signs):
    d=sum(int(signs[i])*unit(keys[i]-keys[i+1]) for i in range(0,8,2))
    v=keys.mean(0)
    return d-v*((v@d)/(v@v))
for name in ['missing','time']:
    cases=[r for r in src if r['t']==name and r['part']=='fit']
    assert len(cases)==8
    signs=[1 if r['gold']=='YES' else -1 for r in cases]
    def logged(r):
        x=next(v for v in log if v['type']=='decision' and v['id']==r['id'])
        return t.frombuffer(bytearray(base64.b64decode(x['key'])),dtype=t.float32).double()
    native_d=unit(contrast(t.stack(list(map(logged,cases))),signs))
    samples=[]
    for r,sign in zip(cases,signs):
        m.taps=[]
        prompt=f"<|message_system|><|content_text|>{r['system']}<|end_message|><|message_system|><|content_text|>Thinking effort level: 0<|end_message|><|message_user|><|content_text|>{r['text']}<|end_message|><|message_model|><|content_text|>"
        ids=tok.encode(prompt).ids
        start=time.monotonic()
        h=m.hidden(ids)
        margin=(30*(head@h[-1]/30).tanh()).diff().neg().squeeze()
        loss=t.nn.functional.softplus(-sign*margin)
        assert [l for l,k,y in m.taps]==[17,17,17,23]
        grads=t.autograd.grad(loss,[y for _,_,y in m.taps])
        anchors.append(m.anchor)
        assert all(t.isfinite(g).all() for g in grads)
        samples.append([(k,g) for (_,k,_),g in zip(m.taps,grads)])
        print(r['id'],len(ids),float(margin.detach()),[round(float(g.norm()),6) for g in grads],time.monotonic()-start,flush=True)
        del h,loss,margin,grads
    ds=[unit(contrast(t.stack([x[j][0][-1].double() for x in samples]),signs)) for j in range(4)]
    for site,sequence in [(17,range(3)),(23,[3])]:
        d=unit(sum(ds[:3])) if site==17 else native_d
        u=-sum((x[j][0].double()@d)@x[j][1].double() for x in samples for j in sequence)/8
        assert u.norm()>0
        result[f'{name}-{site}']=(d,unit(u))
    print('cosine',name,float(native_d@ds[3]),checks,flush=True)
    t.save((result,t.cat(anchors)),f'basis/{name}.pt')
