"""Small shared alphabets for scalar, vector and complex-valued factor pairs."""
import functools, itertools, math
import numpy as np

SQRT2=math.sqrt(2.)
def normalized(z):
    x=np.asarray(z,dtype=float)
    return x/np.sqrt((x*x).mean())

@functools.lru_cache(None)
def quantiles(bits,heavy=False):
    # Lloyd fixed point for deterministic Gaussian or Laplace quadrature.
    edges=np.linspace(-8.,8.,16384)
    wt=np.exp(-np.abs(edges)*SQRT2 if heavy else -.5*edges**2)
    levels=np.linspace(-3.,3.,2**bits)
    for i in range(100):
        ids=np.searchsorted((levels[1:]+levels[:-1])*.5,edges)
        levels=np.bincount(ids,weights=edges*wt)/np.bincount(ids,weights=wt)
    return normalized(levels)[:,None]

def ring(sizes):
    # Ranges in the standard circular Gaussian. Equal phase cells per shell.
    centers=np.sqrt(-2*np.log(1.-(np.cumsum(sizes)-.5*np.array(sizes))/sum(sizes)))
    r=np.linspace(0.,7.,8192)
    w=r*np.exp(-.5*r*r)
    co=np.sinc(1./np.array(sizes))
    for _ in range(48):
        ix=(centers[:,None]**2-2*(centers*co)[:,None]*r).argmin(0)
        next_center=np.array([co[j]*np.dot(w[ix==j],r[ix==j])/max(1e-12,w[ix==j].sum()) for j in range(len(co))])
        centers=next_center
    polar=[]
    for j,(n,rad) in enumerate(zip(sizes,centers)):
        angle=2*math.pi*(np.arange(n)+.5*(j%2))/n
        polar.extend(np.stack([rad*np.cos(angle),rad*np.sin(angle)],axis=1))
    return normalized(polar)

def vectors4():
    # All signed permutations of two nonzero coordinates with three shells.
    bank=[[0]*4]
    for n in (1,2,3,4):
        for idx in itertools.combinations(range(4),n):
            for signs in itertools.product((-1,1),repeat=n):
                row=[0]*4
                for j,s in zip(idx,signs):row[j]=s
                bank.append(row)
    for pos in range(4):
        for other in itertools.product((-1,0,1),repeat=3):
            if sum(v*v for v in other)>2:continue
            for k in [-2,2]:
                entry=list(other)
                entry.insert(pos,k)
                bank.append(entry)
    return normalized(bank)

def vectors8():
    bank=[[0]*8]
    for i,j in itertools.combinations(range(8),2):
        for a,b in itertools.product((-2,2),repeat=2):
            row=[0]*8
            row[i],row[j]=a,b
            bank.append(row)
    bank.extend(z for z in itertools.product((-1,1),repeat=8) if sum(v<0 for v in z)%2==0)
    return normalized(bank)

def twist(bits):
    # Nonlinear phase and radius on the Cartesian grid. z=0 maps to 0.
    grid=normalized(np.arange(1-2**bits,2**bits,2))
    z=(grid[:,None]+1j*grid).ravel()
    u=abs(z)
    phase=.35*np.sin(2*u)
    points=z*(1+.15*u*u)*np.exp(1j*phase)
    return normalized(np.c_[points.real,points.imag])

@functools.lru_cache(None)
def table(bits,name):
    if not 1<=bits<=6:raise ValueError('bit width')
    if name==0:
        if bits==1:z=[-1.,1.]
        else:z=np.arange(-(2**(bits-1)-1),2**(bits-1),1)
        x=normalized(z)[:,None]
    elif name in (1,2):x=quantiles(bits,name==2)
    elif name==3 and bits==1:x=vectors8()
    elif name==3 and bits==2:x=vectors4()
    elif name==4 and bits<=4:
        x=ring({1:[4],2:[5,11],3:[5,11,16,18,14],4:[1,6,12,18,24,30,36,42,45,42]}[bits])
    elif name==5 and bits<=4:x=twist(bits)
    else:raise ValueError('unsupported decoder')
    if len(x)>2**(bits*x.shape[1]) or not np.isfinite(x).all():raise ValueError('bad dictionary')
    return np.ascontiguousarray(x,dtype='<f4')

def roster(method,bits):
    if method not in ('uniform','scalar','vector','phase'):raise ValueError('mode')
    choices=[0]
    if method!='uniform' and bits>1:choices+=[1,2]
    if method in ('vector','phase') and bits<=2:choices.append(3)
    if method=='phase' and bits<=4:choices+=[4,5]
    return choices
