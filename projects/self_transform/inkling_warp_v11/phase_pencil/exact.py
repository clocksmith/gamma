"""Integer determinant and real-root count for small trained layer pairs.

The public orientation of the pencil is det(Q - zP). Coefficients run in
increasing degree. All arithmetic after the explicit quantizer is integer.
"""


def require(x):
    if not x:raise ValueError('invalid pencil')


def determinant(x):
    # Bareiss, pivoting down the current column, exact prior division.
    x=[list(r) for r in x]
    n=len(x)
    prev=sgn=1
    for k in range(n-1):
        i=next((i for i in range(k,n) if x[i][k]),None)
        if i is None:return 0
        if i!=k:
            sgn=-sgn
            x[k],x[i]=x[i],x[k]
        pivot=x[k][k]
        for i in range(k+1,n):
            for j in range(k+1,n):
                x[i][j],r=divmod(pivot*x[i][j]-x[i][k]*x[k][j],prev)
                require(not r)
        prev=pivot
    return sgn*x[-1][-1]


def evaluate(coef,z):
    out=0
    for a in reversed(coef):out=out*z+a
    return out


def polynomial(p,q):
    n=len(p)
    require(n and len(q)==n and all(len(row)==n and all(type(cell) is int for cell in row)
            for row in list(p)+list(q)))
    data=[determinant([[q[i][j]-z*p[i][j] for j in range(n)] for i in range(n)]) for z in range(n+1)]
    f=[0]*(n+1)
    # Newton differences and falling-factorial basis. All monomial
    # coefficients are integers, so the divided differences are integral.
    basis=[1]
    div=1
    y=data
    for k in range(n+1):
        v,r=divmod(y[0],div)
        require(not r)
        for j,w in enumerate(basis):f[j]+=v*w
        basis=[a-k*b for a,b in zip([0]+basis,basis+[0])]
        div*=k+1
        y=[b-a for a,b in zip(y,y[1:])]
    require(all(evaluate(f,i)==x for i,x in enumerate(data)))
    return f


def primitive(x):
    from math import gcd
    y=list(x)
    while y and y[-1]==0:y.pop()
    if not y:return []
    d=gcd(*y)
    return [a//d for a in y]


def negative_remainder(f,g):
    # Multiply only by positive values. Keep Sturm's minus sign.
    u=list(f)
    a=abs(g[-1])
    sign=1 if g[-1]>0 else -1
    while len(u)>=len(g):
        k=len(u)-len(g)
        c=u[-1]*sign
        u=[v*a for v in u]
        for i,d in enumerate(g):u[i+k]-=c*d
        u=primitive(u)
    return [-z for z in u]


def count(raw):
    n=len(raw)-1
    f=primitive(raw)
    if len(f)!=n+1 or n<1:return dict(status='singular')
    g=primitive([j*a for j,a in enumerate(f)][1:])
    degrees=[]
    plus=[]
    while f:
        plus.append(1 if f[-1]>0 else -1)
        degrees.append(len(f)-1)
        if not g:break
        f,g=g,negative_remainder(f,g)
    if degrees[-1]:return dict(status='repeated')
    minus=[v*(-1 if d%2 else 1) for v,d in zip(plus,degrees)]
    def variations(s):return sum(a!=b for a,b in zip(s,s[1:]))
    m=variations(minus)
    p=variations(plus)
    r=m-p
    require(0<=r<=n and (n-r)%2==0)
    return dict(status='simple',real=r,planes=(n-r)//2,left=m,right=p,degree=degrees)


if __name__=='__main__':
    a=[[1,0],[0,1]]
    b=[[0,-1],[1,0]]
    print(polynomial(a,b),count(polynomial(a,b)))
