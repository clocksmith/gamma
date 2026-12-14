"""Independent check of the displayed three-shear identity, including a != c."""
from fractions import Fraction as Q
import itertools,json
from pathlib import Path


def multiply(x,y):
    return [[sum(x[i][k]*y[k][j] for k in range(2)) for j in range(2)] for i in range(2)]


def run():
    doc=Path('BOUND.md').read_text()
    assert '[ 1−bc   −(a+c−abc) ]' in doc and '[   b        1−ab   ]' in doc
    def turn(a):return [[1,-a],[0,1]]
    def other(b):return [[1,0],[b,1]]
    diagonal=off=Q(0)
    n=uneq=0
    for aa,bb,cc in itertools.product((-128,-97,-1,0,1,63,127),repeat=3):
        a,b,c=(Q(k,1024) for k in (aa,bb,cc))
        mat=multiply(turn(c),multiply(other(b),turn(a)))
        assert mat==[[1-b*c,-(a+c-a*b*c)],[b,1-a*b]]
        inverse=multiply(turn(-a),multiply(other(-b),turn(-c)))
        assert multiply(mat,inverse)==[[1,0],[0,1]]
        diagonal=max(diagonal,abs(mat[0][0]),abs(mat[1][1]))
        off=max(off,abs(mat[0][1]),abs(mat[1][0]))
        n+=1
        uneq+=int(mat[0][0]!=mat[1][1])
    assert diagonal<=Q(65,64) and off<=Q(129,512) and uneq>0
    return dict(products=n,unequal_diagonals=uneq,max_checked_diagonal=str(diagonal),max_checked_cross=str(off))


if __name__=='__main__':print(json.dumps(run(),sort_keys=True))
