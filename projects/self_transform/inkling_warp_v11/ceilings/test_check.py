import unittest
from itertools import product,permutations
import solve,check

class Cases(unittest.TestCase):
    def test_graphs(self):
        # Exhaust all 729 three-edge multidigraphs on three possible signatures.
        points=['a','b','c']
        for es in product(list(product(points,repeat=2)),repeat=3):
            ds=solve.bound(es)
            check.check(ds)
            direct=max(sum(p.index(a)<p.index(b) for a,b in es) for p in permutations(points))
            self.assertEqual(ds['ordered'],direct)
            sets=({p for p,m in zip(points,bits) if m} for bits in product((0,1),repeat=3))
            self.assertEqual(ds['complete'],max(sum(x not in g and y in g for x,y in es) for g in sets))
    def test_chain(self):
        a=solve.bound([('x','y'),('y','z'),('z','z')])
        self.assertEqual([a['identical'],a['ordered'],a['complete']],[1,2,1])
        bad=dict(a,ordered=3)
        with self.assertRaises(AssertionError):check.check(bad)
        bad=dict(a,correct=6)
        with self.assertRaises(AssertionError):check.check(bad)
    def test_same_but_more(self):
        # Reject a consistent lower witness that is not an upper bound.
        a=solve.bound([('a','b')]*2+[('b','a')])
        a.update(cut=['a'],complete=1)
        with self.assertRaises(AssertionError):check.check(a)

if __name__=='__main__':unittest.main()
