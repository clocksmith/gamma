"""Run from the pilot directory. Synthetic, no corpus or model training required."""
import struct
import unittest

import torch

import controls
from ledger import decision, price, shape, verdict
from mapping import END, SPEC, Vocabulary, digest, wire_map
from predictors import Model, assets, batches, events, quant, tune_bits


def fixture():
    small = [bytes([i]) for i in range(256)]
    children = [(97,98),(98,99)] + [(i,255-i) for i in range(62)]
    for a,b in children:
        small.append(small[a]+small[b])
    broad = small+[b"abc", b"abcd", bytes(16)]
    for i in range(65536):
        if len(broad) == 1024:
            break
        word = i.to_bytes(2, "big")
        if word not in broad:
            broad.append(word)
    s = struct.pack("<H", 320) + b"".join(struct.pack("<HH", *pair) for pair in children)
    b = struct.pack("<H", 1024) + b"".join(bytes([len(w)])+w for w in broad[256:])
    return s, b, wire_map(small, broad)


class Pilot(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        torch.set_num_threads(2)
        cls.s,cls.b,cls.m = fixture()
        cls.v = Vocabulary(cls.s,cls.b,cls.m)
        cls.ids = list(range(1024)) + [256,320,321,320,256,0,255]

    def test_inverse(self):
        self.assertEqual(digest(self.s+self.b+self.m), SPEC["fixture"]["sha256"])
        actions = (a for token in self.ids for a in self.v.paths[token])
        self.assertEqual(list(self.v.inverse(actions)), self.ids)
        self.assertEqual(self.v.paths[320], (256,99,END))
        self.assertEqual(self.v.words[:256], [bytes([i]) for i in range(256)])

    def test_reject(self):
        for bad in SPEC["fixture"]["badRoutes"] + [[256,100],[0,0,0,END]]:
            with self.assertRaises(ValueError):
                list(self.v.inverse(bad))
        m = self.m
        for bad in [m[:-1], m+b"x", m[:1]+b"\1"+m[2:], m[:-2]+bytes(2),
                    m[:5]+m[:5]+m[10:],
                    m[:1600]+struct.pack("<B4H",4,97,98,99,END)+m[1607:]]:
            with self.assertRaises(ValueError):
                Vocabulary(self.s,self.b,bad)
        with self.assertRaises(ValueError):
            Vocabulary(self.s[:2]+b"\0\1"+self.s[4:],self.b,m)
        with self.assertRaises(ValueError):
            Vocabulary(self.s,self.b[:5]+self.b[2:5]+self.b[8:],m)

    def test_events(self):
        data, counts = events(self.ids, self.v)
        self.assertEqual((len(data), counts["ambiguousEnds"], counts["forced"]),
                         (1752,11,1033))
        self.assertEqual(data[0,:8].tolist(), [-1]*8)
        sample,_ = events([320,0], self.v)
        self.assertEqual(sample[1,:8].tolist(), [-1]*8)
        self.assertEqual(sample[-1,7].item(), 320)
        self.assertEqual([len(x) for x in batches(7815,0)], [3]+[2]*3906)

    def test_head_and_assets(self):
        for arm in ("C6", "C7", "mapped"):
            model = Model(arm, 12, self.v)
            data,_ = events(self.ids if arm!="C6" else list(range(256)),
                            self.v if arm=="mapped" else None)
            logits,_,_ = model(data)
            self.assertTrue(torch.isfinite(logits.gather(1, data[:,-1:])).all())
            if arm == "mapped":
                self.assertTrue(torch.isneginf(logits[0,END]))
                self.assertTrue(torch.isfinite(logits[:,END]).any())
            bits, end = tune_bits(model, data)
            self.assertTrue(bits > end >= 0)
            a = assets(model, data)
            self.assertEqual(len(a["weights"])+len(a["biases"])//4,
                             sum(p.numel() for p in model.parameters()))
            self.assertEqual(len(a["scales"]),6)
        self.assertEqual(quant(torch.tensor([-1.5,0.5]),0,"i1"), b"\xfe\x01")

    def test_reference(self):
        tune = b"".join(self.v.words[i] for i in self.ids)
        for trie in (False,True):
            r = controls.static(self.v, [0,0], self.ids, tune, trie)
            self.assertEqual(r["events"], 1752 if trie else 1031)
        for k in (128,192,224):
            order = list(reversed(range(1024)))
            coded = controls.rank_data(controls.rank_codes(order,k),self.ids)
            self.assertEqual(list(controls.unrank(coded,order,k)),self.ids)
            for bad in (bytes([k]),b"\xff\xff"):
                with self.assertRaises(ValueError):
                    list(controls.unrank(bad,order,k))

    def test_ranked_backends(self):
        import tempfile
        from pathlib import Path
        raw = b"".join(self.v.words[i] for i in self.ids)
        train = (raw*(2000000//len(raw)+1))[:2000000]
        with tempfile.TemporaryDirectory() as root:
            rows = list(controls.ranked(train, raw, Path(root), self.v,
                                        self.v.tokenize(train), self.ids))
        self.assertEqual(len(rows), 6)
        self.assertTrue(all(0 < r["factor"][0] <= r["factor"][1] for r in rows))

    def test_range(self):
        ids = [0,1]*128
        cdf = [0,1,65536]
        stream = controls.encode((cdf[x],cdf[x+1]) for x in ids)
        self.assertEqual(digest(stream),"a1332fadb45b854b5de99b9c37c3834e82e42a597473881d78bfbd695e2c5900")
        self.assertEqual(controls.encode([]),bytes(8))
        for bad in (stream[:-1],stream+b"x",b"\xff"+stream[1:]):
            with self.assertRaises(ValueError):
                r = controls.Reader(bad)
                for _ in ids:
                    r.take(cdf)
                r.finish()

    def test_arithmetic(self):
        self.assertEqual(shape("C6",2000000)["hidden"],214)
        self.assertEqual(shape("C7",832198)["hidden"],470)
        self.assertEqual(shape("mapped",2000000)["hidden"],143)
        hist = {k:dict(bytes=n) for k,n in zip(("both","left","right"),(15,8,10))}
        self.assertEqual(price(11,9,hist)["adjusted"], 7*8+9+128)
        self.assertEqual(verdict(102,100),"REQUIRE_S1")
        self.assertEqual(verdict(103,100),"MISS")
        with self.assertRaises(ValueError):
            decision([])
