"""Stress the scalar map at every supported BF16 input paired with a signed site maximum."""
import hashlib,json
import numpy as np
from labels import need,LIVE,SIGN,bits,gs,HOME
from owner import Owner,menus,library,paths,ORDERS,PATH
from oracle import image
from measure_codes import sample

MANIFEST=json.loads((HOME.parent/'response/domain.json').read_text())


def reject():
    lib=menus()['learned']
    checks=[]
    def test(name,method,arrays,error):
        initial=gs.anchors(arrays)
        try:method()
        except error:pass
        else:raise ValueError('allowed '+name)
        need(initial==gs.anchors(arrays),'refusal changed data')
        checks.append(name)
    q=sample()
    e=Owner(q,lib)
    for want in ('AA','ABD','ABCC','',('A',),b'A','a'):
        test('order '+repr(want),lambda:e.move(want),q,ValueError)
    for pack in ((lib[0],)*3,(lib[0][:-1],*lib[1:]),lib[:2]):
        test('invalid library',lambda:Owner(q,pack),q,ValueError)
    test('alias',lambda:Owner(q|{23:q[11]},lib),q,ValueError)
    e.move('AB')
    e.packets=lib[::-1]
    test('swapped library',lambda:e.move('ABC'),q,ValueError)
    e.packets=lib
    q[17].view('u4')[0,0]^=1
    test('changed word',lambda:e.move('ABC'),q,ValueError)
    q[17].view('u4')[0,0]^=1
    need(e.move('')['sha']==e.root,'restore after error')
    for col in (-129,-1):
        for bad in (bits(0.625),bits(2.**-30)+1,0x7fc00000,0x7f800000):
            q[23].view('u4')[-1,col]=bad
            e=Owner(q,lib)
            test(f'bad at end {col} {bad:x}',lambda:e.move('ABC'),q,OverflowError)
            need(e.current=='' and e.good,'invalidated on dry run')
        q[23].view('u4')[-1,col]=0
    return checks


def mass(site):
    # Four layouts, repeated padding only after all specified samples.
    peak=bits(MANIFEST['matrices'][str(site)]['max_abs'])
    h=(len(LIVE)*4+1023)//1024
    a=np.zeros((h*1024,3),dtype='u4')
    for j in range(4):
        block=a[j*len(LIVE):(j+1)*len(LIVE)]
        block[:,j%2]=LIVE
        block[:,1-j%2]=peak|(SIGN if j>=2 else 0)
    # Physical head channels lie 128 FP32 words apart.
    words=a.reshape(h,8,128,3).transpose(0,1,3,2).copy().reshape(h,-1)
    need(np.array_equal(words.reshape(-1,3,128).transpose(0,2,1).reshape(-1,3),a),'stride')
    return words.view('f4')


def shell():
    pack=menus()['heavy']
    materials=library(pack)
    w={k:mass(k) for k in gs.SITES}
    owner=Owner(w,pack)
    oracle={str(k):image(a,materials[k]) for k,a in w.items()}
    first={}
    flips=[0,0]
    for name in ORDERS:
        action=owner.move(name)
        first[name]=action['sha']
        for k,x in w.items():
            note=oracle[str(k)]
            need(note['orders'][name]['digest']==hashlib.sha256(x.tobytes()).hexdigest(),'stress oracle')
            need(action['site'][str(k)][1:5]==note['counts'] and
                 action['site'][str(k)][5]==note['steps'],'selection')
            z=x.view('u4').reshape(-1,3,128).transpose(0,2,1).reshape(-1,3)
            for j in range(4):
                block=z[j*len(LIVE):(j+1)*len(LIVE),:2]
                packed=block[:,0].astype('u8')+(block[:,1].astype('u8')<<32)
                need(len(np.unique(packed))==len(LIVE),'pair collision')
                end=block[:,j%2]
                for t,sign in enumerate((0,SIGN)):
                    pick=((LIVE&SIGN)==sign)&((LIVE&0x7fffffff)>0)&((LIVE&0x7fffffff)<bits(2.**-23))
                    flips[t]+=int((((end&SIGN)!=sign)&pick).sum())
        need(owner.move('')['sha']==owner.root,'root')
    for name in PATH:
        need(owner.move(name)['sha']==(first[name] if name else owner.root),'stress path')
    need(min(flips)>0,'zero crossings')
    return dict(n=len(LIVE)*12,tiny=int(((LIVE&0x7fffffff)<bits(2.**-23)).sum())*12,
                orders=len(ORDERS),cases=len(LIVE)*12*len(ORDERS),origin=owner.root,
                signs=flips,hashes=first,moves=2*len(ORDERS)+len(PATH),
                choices={k:{x:y for x,y in rec.items() if x!='orders'} for k,rec in oracle.items()})


def mixtures():
    out=[]
    for name,pack in menus().items():
        mats=sample()
        expected=library(pack)
        check={str(k):image(x,expected[k]) for k,x in mats.items()}
        log=paths(mats,pack,check)
        out.append(dict(menu=name,lowered=sum(x['lowered'] for x in check.values()),
                        moved=log[0]['sha'],root=log[-1]['sha'],transitions=len(log)))
    need(out[1]['lowered']>0,'weak stress')
    return out


if __name__=='__main__':
    print(json.dumps(dict(refusals=reject(),stress=shell(),random=mixtures()),sort_keys=True))
