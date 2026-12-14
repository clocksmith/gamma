"""Rebuild readouts independently, check outputs on the arithmetic grid twice."""
from __future__ import annotations
import hashlib,sys,json,struct,math
from pathlib import Path
import numpy as np
from audit_functions import read,need,SITE
from policy_audit import rows,tally
from check_policy import pointwise


def sha(b):
    return hashlib.sha256(b).hexdigest()


def unpack(blob,key,bits):
    need(blob[:4]==b'PC12' and blob[4:8]==bytes((1,ord(key),bits,4)) and
         blob[8:16].hex()=='ddc09c8c476cdecd' and sha(blob[:-32])==blob[-32:].hex(),'tag')
    b=np.asarray(struct.unpack('<ffff',blob[16:32]))
    if bits==32:
        pos=32+4*2304*4
        w=np.array(struct.unpack('<9216f',blob[32:pos])).reshape(4,2304)
    else:
        need(bits==3 and len(blob)<=4092,'3-bit budget')
        scales=struct.unpack('<ffff',blob[32:48])
        pos=48+3456
        vals=[]
        for j in range(48,pos,3):
            u=int.from_bytes(blob[j:j+3],'little')
            vals.extend(2*((u>>s)&7)-7 for s in range(0,24,3))
        w=(np.array(vals).reshape(4,2304)*np.array(scales)[:,None]).astype('f4').astype('f8')
    need(np.isfinite(w).all() and np.isfinite(b).all(),'numeric')
    words=[]
    for i in range(4):
        p=pos+2
        pos=p+int.from_bytes(blob[pos:p],'little')
        words.append(blob[p:pos].decode('ascii'))
    need(pos+32==len(blob) and len(set(words))==4 and sorted(words)==words,'size')
    # Check that index i denotes the correct fit class without importing render().
    mapping=[]
    for word in words:
        wins=[]
        for i in range(4):
            target=(i,None) if key=='A' else (None,i)
            z=pointwise(word,*target)
            tally(z,target)
            if z['passed']:wins.append(i)
        need(len(wins)==1,'ambiguous')
        mapping+=wins
    need(sorted(mapping)==[0,1,2,3],'class omission')
    return (w,b,words),mapping


def score(h,d):
    w,b,words=d
    z=h.astype('f8')@w.T+b
    order=np.argsort(z,axis=1)
    gap=np.min(np.diff(np.take_along_axis(z,order[:,-2:],axis=1),axis=1))
    need(gap>0,'tied logits')
    return z,[words[q] for q in order[:,-1]],float(gap)


def check_fit(block,data,info,skill,bits):
    (w,b,words),mapping=unpack(block,skill,bits)
    need(sha(block)==info['sha'] and len(block)==info['bytes'] and info['fit_s']>0 and info['decode_s']>0,'bytes')
    need(info['expanded']==36880 and info['parameters']==9220 and sum(map(len,words))==info['targets'],'costs')
    y=np.array([mapping.index(i%4) for i in range(16)])
    u=data.astype('f8')
    center=u.mean(0)
    x=u-center
    penalty=np.sum(x*x)/320
    need(abs(info['penalty']-penalty)<1e-8*penalty and penalty>0,'penalty')
    alpha=np.linalg.solve(x@x.T+np.eye(16)*penalty,(np.arange(4)==y[:,None]).astype(float)-.25)
    target=(x.T@alpha).T
    if bits==32:approx=target
    else:
        scale=np.linalg.norm(target,axis=1)/192
        for j in range(7):
            c=np.minimum(7,2*np.floor(abs(target)/(2*scale[:,None]))+1)*np.where(target>=0,1,-1)
            if j==6:break
            scale=np.einsum('ij,ij->i',c,target)/np.sum(c*c,axis=1)
            if j==5:scale=scale.astype('f4').astype('f8')
        approx=c*scale[:,None]
    need(np.allclose(approx,w,atol=2e-11,rtol=1e-6),'trained row')
    need(np.allclose(b,.25-w@center,atol=2e-7,rtol=1e-6),'offset')
    sc,_,_=score(data,(w,b,words))
    need(info['fit_hits']==int((sc.argmax(1)==y).sum()),'fit behavior')
    return w,b,words


def assess(study,bits,root,data,layout):
    model={}
    for k in 'AB':
        model[k]=check_fit((root/f'{k}{bits}.bin').read_bytes(),data[k+'-FIT'],study['fits'][k],k,bits)
    truth=rows()
    records={}
    for label,source in [('A',['A-DEV']),('B',['B-DEV']),('joint',['AB-DEV']),('split',['split-A','split-B'])]:
        skills=label if label in ('A','B') else 'AB'
        act=study['predictions'][label]
        answers={}
        gaps=[]
        for n,k in enumerate(skills):
            v,answers[k],gap=score(data[source[n%len(source)]],model[k])
            gaps.append(gap)
            saved=np.asarray(act['scores'][k])
            need(np.allclose(saved,v,atol=1e-4,rtol=2e-5) and
                 np.all(v.argmax(1)==saved.argmax(1)),'saved logits')
        if len(skills)==1:raw=answers[skills]
        else:
            raw=[]
            for x,z in zip(answers['A'],answers['B'],strict=True):
                stem,last=z.rsplit('return a+b;',1)
                need(last=='}' and x.split('{',1)[0]=='fn count(a,b)','template ends')
                raw.append(stem+x.split('{',1)[1])
        body=''.join(a+'\n' for a in raw).encode()
        need(act['body']==raw and act['bytes']==len(body) and sha(body)==act['sha'],'wire')
        hits=[]
        correct=[]
        domains=[0]*3
        keys=[k for part in layout[source[0]] for k in part['keys']]
        need(keys==sorted(truth[skills]) and all(keys==[k for r in layout[h] for k in r['keys']] for h in source),'ids')
        for key,r in zip(keys,raw,strict=True):
            target=truth[skills][key]
            z=pointwise(r,*target)
            need(z['valid'],'syntax')
            v=tally(z,target)
            hits.append(v)
            for i,n in enumerate([49,28,4]):domains[i]+=int(v[i]==n)
            if z['passed']:correct.append(key)
        entries=[part for s in source for part in layout[s]]
        charges={u:sum(x[u] for x in entries) for u in ('nodes','tokens','seconds')}
        head=act['serve_s']
        need(head>0,'readout clock')
        records[label]=dict(count=len(raw),correct=correct,inputs=hits,domains=domains,streams=len(source),
                 min_margin=round(min(gaps),10),head_s=head,total_s=head+charges['seconds'],**charges)
    return dict(scores=records,fits=study['fits'])


def report(root,src):
    opening=read(root/'opening.json')
    end=read(root/'closing.json')
    ref=read(src/'language-qualification.json')['session']
    need(opening['full']==end['whole']==ref['anchor']['whole'] and opening['root']==end['root']==SITE,'hash')
    a=opening['facts']
    b=end['facts']
    need(a['sha']==b['sha']==ref['original'] and a['raw_sha']==b['raw_sha'] and
         a['yes']==b['yes'] and a['no']==b['no'],'factual identity')
    facts=sum(q['gold']==('YES' if p>n else 'NO') for q,p,n in zip(read(src/'retain.json'),a['yes'],a['no'],strict=True))
    events=[json.loads(x) for x in (root.parent/'outside-log.jsonl').read_text().splitlines()]
    need([x['event'] for x in events]==['loaded','open']+['hidden']*7+['control','control','closed'],'session')
    need([x['precision'] for x in events[-3:-1]]==[3,32],'controls')
    layout=read(root/'work.json')
    saved=read(src/'outside-layout.json')
    data={}
    cost={}
    for ev in events[2:9]:
        k=ev['tag']
        raw=(root/(k+'.f32')).read_bytes()
        need(k not in data and sha(raw)==ev['sha'] and len(raw)==9216*ev['n'],'features')
        f=np.frombuffer(raw,'<f4').reshape(-1,2304)
        need(np.isfinite(f).all() and len(f)==len(layout[k])*8,'coverage')
        data[k]=f
        need([dict((a,b) for a,b in r.items() if a!='seconds') for r in layout[k]]==saved[k] and
             all(math.isfinite(r['seconds']) and r['seconds']>0 for r in layout[k]),'feature work')
        if k.endswith('-FIT'):cost[k]={j:sum(r[j] for r in layout[k]) for j in ('tokens','nodes','seconds')}
    need(set(saved)==set(data)==set(layout) and sum(x.nbytes for x in data.values())==884736,'complete')
    results={str(bits):assess(read(root/f'pc{bits}.json'),bits,root,data,layout) for bits in [3,32]}
    return dict(readouts=results,fit_prompts=cost,whole=end['whole'],root=end['root'],peak=end['peak'],
                original=facts,retained=facts,total_s=end['s'])


if __name__=='__main__':
    print(json.dumps(report(Path(sys.argv[1]),Path(sys.argv[2])),indent=1,sort_keys=True))
