"""A compact outside rival. Read existing states once, copy complete words in order."""
from hashlib import sha256
import json
from pathlib import Path
import struct
import sys
import numpy as np
from desks import inputs,key,DESKS
from field_data import states
from desk_text import fields

RULES=('float','sign','balanced','ternary')
D=2304


def view(h,look):
    x=h.astype(np.float64)
    # The previous word for the first and the next word for the last are their own states.
    z=x[1:].copy()
    if look:
        z[:-1]+=.5*x[2:]
        z[-1]+=.5*x[-1]
        z[1:]-=.5*x[1:-1]
        z[0]-=.5*x[1]
    return x[:1],z


def solve(data,names):
    labels=sorted(set(names))
    assert data.ndim==2 and data.shape==(len(names),D)
    mu=data.mean(0)
    z=data-mu
    norm=np.sqrt((z*z).sum()/len(names))
    x=z/norm
    y=np.equal.outer(names,labels).astype(float)
    b=y.mean(0)
    a=x@x.T
    a.flat[::len(a)+1]+=.25
    w=x.T@np.linalg.solve(a,y-b)
    h=x.T@x
    h.flat[::D+1]+=.25
    return labels,mu,norm,b,w,h


def binary(w,h,limit):
    # One move per column per round, maintain the full gradient by a rank-one change.
    step=np.mean(abs(w),axis=0)
    u=np.where(w<0,-step,step)
    diff=h@(u-w)
    count=0
    if limit:
        diag=h.diagonal()[:,None]
        for _ in range(limit):
            # Flipping u[i,j] changes quadratic error by 4*u[i,j]*(Hii*u[i,j]-diff[i,j]).
            gain=u*(diff-diag*u)
            ids=np.argmax(gain,axis=0)
            js=np.where(gain[ids,np.arange(len(ids))]>1.e-13)[0]
            if len(js)==0:break
            i=ids[js]
            diff[:,js]-=h[:,i]*(2*u[i,js])
            u[i,js]*=-1
            count+=len(js)
    return u,count


def code(sol,method):
    labels,mu,norm,b,w,h=sol
    moves=0
    if method=='float':u=w
    elif method=='ternary':
        # Best Euclidean signed ternary representation per column. Five trits occupy one byte.
        u=np.zeros_like(w)
        for j,v in enumerate(w.T):
            order=np.argsort(-abs(v),kind='stable')
            mag=abs(v[order]).cumsum()
            n=1+np.argmax(mag**2/np.arange(1,D+1))
            take=order[:n]
            u[take,j]=np.sign(v[take])*mag[n-1]/n
    else:u,moves=binary(w,h,512 if method=='balanced' else 0)
    g=u/norm
    error=float(np.sum((u-w)*(h@(u-w))))
    return {k:(a,p) for k,a,p in zip(labels,g.T,b-mu@g,strict=True)},error,moves


def encode(mode,look,sections):
    body=bytearray(struct.pack('<4sBBBB',b'QA15',RULES.index(mode),look,*(len(c) for c,_ in sections)))
    for catalog,model in sections:
        for name in catalog:
            raw=name.encode('ascii')
            body+=struct.pack('B',len(raw))+raw
            v,b=model[name]
            body+=struct.pack('<f',b)
            if mode=='float':body+=v.astype('<f4').tobytes()
            elif mode=='ternary':
                scale=max(abs(v))
                assert (v==np.sign(v)*scale).all()
                body+=struct.pack('<f',scale)
                digits=1+np.pad(np.sign(v).astype('i4'),(0,1)).reshape(-1,5)
                body+=(digits@(3**np.arange(5))).astype('u1').tobytes()
            else:
                scale=abs(v[0])
                assert np.all(abs(v)==scale)
                body+=struct.pack('<f',scale)+np.packbits(v<0,bitorder='little').tobytes()
    return bytes(body)+sha256(body).digest()


def decode(buf):
    if sha256(buf[:-32]).digest()!=buf[-32:]:raise ValueError('digest')
    tag,i,look,na,nb=struct.unpack_from('<4sBBBB',buf)
    if tag!=b'QA15' or look>1 or i>=len(RULES):raise ValueError('version')
    mode=RULES[i]
    idx=8
    out=[]
    for n in (na,nb):
        labels=[]
        matrix=[]
        for _ in range(n):
            size=buf[idx]
            labels.append(buf[idx+1:idx+size+1].decode('ascii'))
            idx+=1+size
            b,=struct.unpack_from('<f',buf,idx)
            idx+=4
            if mode=='float':
                w=np.frombuffer(buf,dtype='<f4',count=D,offset=idx)
                idx+=D*4
            else:
                c,=struct.unpack_from('<f',buf,idx)
                if c<0:raise ValueError('scale')
                idx+=4
                width=461 if mode=='ternary' else 288
                code=np.frombuffer(buf,dtype='u1',count=width,offset=idx)
                if width==461:
                    digits=((code[:,None]//(3**np.arange(5)))%3).ravel()
                    if int(code.max())>=243 or digits[-1]!=1:raise ValueError('trits')
                    w=(digits[:-1]-1.)*c
                else:w=(1.-2*np.unpackbits(code,bitorder='little'))*c
                idx+=width
            matrix.append(np.r_[w,b])
        a=np.asarray(matrix,dtype=np.float64)
        if not n or len(set(labels))!=n or not np.isfinite(a).all():raise ValueError('table')
        out.append((labels,a[:,:D].T,a[:,D]))
    if idx!=len(buf)-32:raise ValueError('tail')
    return look,out


def path(tags,score):
    # Maximum sum over legal span strings of one to four complete arguments.
    states={(0,'O'):(0.,())}
    for row in score:
        out={}
        for (n,old),(v,p) in states.items():
            for k,q in zip(tags,row,strict=True):
                if k.startswith('I-') and old[2:]!=k[2:]:continue
                j=n+k.startswith('B-')
                if j>4:continue
                candidate=(v+float(q),p+(k,))
                if (j,k) not in out or candidate>out[j,k]:out[j,k]=candidate
        states=out
    return max(value for (n,k),value in states.items() if n)[1]


def predict(decoded,row,observed):
    look,(titles,roles)=decoded
    x,z=view(observed,look)
    labels,w,b=titles
    action=labels[np.argmax(x@w+b)]
    tags,w,b=roles
    route=path(tags,z@w+b)
    return action,fields(row['text'].split(),route)


def run(folder,capture):
    h=states(folder,capture)
    tasks=list(inputs(folder))
    expected={r['case']:r for r in json.loads((folder/'slot-judge.json').read_bytes())['dev']}
    for rich in (False,True):
        fit=[r for d,f,v,t in tasks for r in (f+v if rich else f)]
        for look in (False,True):
            a,b=zip(*(view(h[r['case']],look) for r in fit))
            title=solve(np.concatenate(a),[r['action'] for r in fit])
            tags=solve(np.concatenate(b),[k for r in fit for k in r['tags']])
            for method in RULES:
                x,ea,fa=code(title,method)
                y,eb,fb=code(tags,method)
                out=[]
                for d,f,v,t in tasks:
                    local=f+v if rich else f
                    names=sorted({k for r in local for k in r['tags']})
                    blob=encode(method,look,[(DESKS[d].split(),x),(names,y)])
                    if method!='float':assert len(blob)<=16384
                    active=decode(blob)
                    table=[]
                    for r in t:
                        a,b=predict(active,r,h[r['case']])
                        q=expected[r['case']]
                        table.append([key(r['case']),int(a==q['action']),int(b==q['args']),key([a,b])])
                    out.append(dict(desk=d,packet=sha256(blob).hexdigest(),size=len(blob),records=table))
                yield dict(n=len(fit),look=look,method=method,error=[ea,eb],flips=[fa,fb],outputs=out)


if __name__=='__main__':
    for r in run(*map(Path,sys.argv[1:])):
        print(json.dumps(r,separators=(',',':'),sort_keys=True))
