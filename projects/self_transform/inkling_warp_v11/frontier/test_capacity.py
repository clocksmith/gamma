from unittest import TestCase
from itertools import product,permutations
import random
from capacity import solve,counts,le
class Test(TestCase):
    def check(self,x):
        # Enumerate weak rankings of the distinct 2D points by all linear extensions.
        pairs=[(j,j+1) for j in range(0,len(x),2)]
        best={k:0 for k in ['correct','complete','ordered']}
        for perm in permutations(set(x.values())):
            rank={point:i for i,point in enumerate(perm)}
            if any(le(a,b) and rank[a]>rank[b] for a in rank for b in rank):continue
            for j in range(-1,len(rank)):
                q=counts(pairs,{k:rank[v]-j for k,v in x.items()})
                for f in best:best[f]=max(best[f],q[f])
        results=solve(pairs,x)
        for k in best:
            self.assertEqual(results[k]['maximum'],best[k])
            scores=results[k]['scores']
            self.assertFalse(any(le(x[a],x[b]) and scores[a]>scores[b] for a in x for b in x))
    def test_degenerate(self):
        self.check({i:(0,0) for i in range(6)})
    def test_cross(self):
        self.check({0:(0,2),1:(2,0),2:(2,0),3:(0,2)})
    def test_one(self):
        for xs in product(range(3),repeat=4):self.check({i:(j,) for i,j in enumerate(xs)})
    def test_random(self):
        gen=random.Random(1107)
        for _ in range(125):
            self.check({i:(gen.randrange(4),gen.randrange(4)) for i in range(6)})
