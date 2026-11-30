"""Synthetic tests only. No corpus discovery or path outside this directory."""
import itertools
import random
import unittest

import method
from method import Plan, Vocabulary


def decode(tokens, vocab):
    return b''.join(bytes([-1-g]) if g < 0 else vocab.entries[g] for g in tokens)


def brute(data, ids, vocab, width, raw_cost=1):
    dp = [0]*(len(data)+1)
    for i in range(len(data)-1,-1,-1):
        dp[i] = min([width+raw_cost+dp[i+1]] + [width+dp[i+len(vocab.entries[g])] for g in ids
                    if data.startswith(vocab.entries[g],i)])
    return dp[0]


class MethodTests(unittest.TestCase):
    def test_dp_and_binary_escape(self):
        v = Vocabulary((b'a',b'ab',b'ba',b'bb',b'bab'),())
        for length in range(6):
            for letters in itertools.product((97,98,255),repeat=length):
                data = bytes(letters)
                for objective in ('tokens','bytes'):
                    p = Plan((0,1,2,3,4), objective=objective)
                    seq = method.encode([data],v,p)[0]
                    self.assertEqual(decode(seq,v), data)
                    w, raw = (3,8) if objective == 'bytes' else (1,1)
                    self.assertEqual(w*len(seq)+raw*sum(i<0 for i in seq),brute(data,p.ids,v,w,raw))

    def test_rank_and_file_ownership(self):
        v = Vocabulary((b'a',b'b',b'ab',b'ba'),())
        # Two owners, identical blocks. v('ab')=(1,2), so neither coordinate
        # alone lies in the rank-one subspace. Whole programs are ineligible.
        members, m = method.quotient((b'ab',b'ab'),v)
        self.assertEqual((m['rank'],m['alphabet'],m['blocks']),(1,2,1))
        self.assertFalse(members)
        # One owner with a repeated pair is still one witness. Singleton cuts
        # now force both byte-coordinate vectors into the block span.
        members, m = method.quotient((b'abab',),v)
        self.assertEqual((m['rank'],m['alphabet'],m['blocks']),(2,2,2))
        self.assertEqual(members,{0,1})
        # In a genuine nontrivial E(0), both bytes in 'ab' are coupled but the
        # proper shared fragment is legal. Prime-weighted v('abab') is 5v('ab').
        members, m = method.quotient((b'abab', b'ababab'),v)
        self.assertEqual((m['rank'],m['alphabet']),(1,2))
        self.assertEqual(members,{2})

    def test_full_plans(self):
        files=[b'abab xx 66',b'abab y 55',b'abab xx 44']*3
        v=method.train(files)
        self.assertEqual(v,method.train(list(reversed(files))))
        self.assertEqual(len(set(v.entries)), len(v.entries))
        self.assertLessEqual(len(v.entries),255)
        for cap in (4,8,64,128,256):
            plans=method.fit(files,v,cap)
            for name,p in plans.items():
                self.assertLess(len(p.ids),cap)
                for data,seq in zip(files+[b'\xff\x00z'],method.encode(files+[b'\xff\x00z'],v,p)):
                    self.assertEqual(decode(seq,v),data,name)
                    self.assertTrue(all(g in p.ids for g in seq if g>=0))
            def cost(name):
                return sum(1+(g<0) for seq in method.encode(files,v,plans[name]) for g in seq)
            self.assertEqual(cost('bpe_exact'),cost('drop_unused'))
            self.assertEqual(cost('bpe_exact'),cost('tie_aware'))
            self.assertLessEqual(len(plans['tie_aware'].ids),len(plans['drop_unused'].ids))
            for objective,num in [('tokens',5),('bytes',15)]:
                a,b=plans['ordinary_'+objective],plans['sixbit_'+objective]
                self.assertEqual(a.metrics['proposals'],b.metrics['proposals'])
                self.assertEqual(a.metrics['proposals'],num if cap>=8 else (10 if objective=='bytes' else 5))
                self.assertEqual(a.metrics['full_dp_calls'],2*a.metrics['proposals'])

    def test_byte_scores_match_wire_bits(self):
        v=Vocabulary((b'a',b'abc',b'd'),())
        docs=[b'abc\xff',b'da',b'']
        p=Plan((0,1,2),objective='bytes')
        _,lengths,streams=method.run_dp(docs,v,p,True)
        bits=[[2+(8 if g<0 else 0) for g in seq] for seq in streams]
        self.assertEqual(method.measure(lengths,p)[0],3+sum((sum(chunks)+7)//8 for chunks in bits))

    def test_native_merge_order_and_pretokens(self):
        v=Vocabulary((b'a',b'b',b'ba',b'ab'),((b'b',b'a'),(b'a',b'b')))
        self.assertEqual(method.encode([b'aba'],v,Plan((0,1,2,3),True)),[[0,2]])
        self.assertEqual(method.encode([b'\xff\x00'],v,Plan((),True)),[[-256,-1]])
        rng=random.Random(0)
        data=[bytes(rng.randrange(256) for _ in range(200)) for _ in range(20)]
        v=method.train(data)
        for cap in [64,128,256]:
            p=Plan(tuple(range(min(cap-1,len(v.entries)))),True)
            self.assertEqual([decode(seq,v) for seq in method.encode(data,v,p)],data)

if __name__ == '__main__':
    unittest.main()
