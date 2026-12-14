"""Tests only. The synthetic original can cover all 8,192 admissible row symbols."""
import itertools,unittest,os,tempfile
from pathlib import Path
import numpy as np
from contract import *
from resident_rows import Resident,library
import target,measure

def packets(seed):
    rng=np.random.default_rng(seed)
    def envelope(i):
        head=header(i)
        v=rng.integers(0,241 if i==B else 256,CODE_BYTES,dtype=np.uint8).tobytes()
        return head+bytes.fromhex(sha(head,v))+v
    return [envelope(k) for k in range(3)]

class TestRows(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.files=[Path(self.tmp.name,k) for k in KEYS]
        self.cr=library(os.environ.get('LIB','./rows.so'))
        self.words=np.arange(K*D,dtype='uint32')%8192
        self.words=((self.words%4096)+12288+32768*(self.words//4096)).reshape(K,D).astype('<u2')
        self.ids=np.arange(K,dtype='<i4')
        self.test_packets=packets(20455)
        for f,p in zip(self.files,self.test_packets,strict=True):f.write_bytes(p)
        self.meta=target.project(self.words,self.test_packets)
    def test_permutation(self):
        # Every removal order, then load each in every insertion order.
        for layout in KINDS:
            x=Resident(self.cr,self.words,layout,self.meta,self.ids)
            for load,unload in itertools.product(itertools.permutations(range(3)),repeat=2):
                for j in load:x.install(j,self.files[j])
                for j in unload:
                    y,body=x.read(j,True)
                    self.assertEqual(sha(y),self.meta['readouts'][j+1])
                    self.assertEqual(body.tobytes(),self.test_packets[j][64:])
                    x.remove(j)
                self.assertEqual(x.m,0)
                y,_=x.read(-1)
                self.assertEqual(sha(y),self.meta['readouts'][0])
    def test_without_files(self):
        for layout in KINDS:
            x=Resident(self.cr,self.words,layout,self.meta,self.ids)
            for j in range(3):
                self.files[j].write_bytes(self.test_packets[j])
                x.install(j,self.files[j])
                self.files[j].unlink()
            for j in [1,0,2]:x.remove(j)
            self.assertEqual(x.hash(),self.meta['states'][layout][0])
    def test_corruption(self):
        for layout in KINDS:
            cases=measure.rejected(self.words,layout,self.cr,self.files,self.meta,self.ids)
            self.assertEqual(len(cases),8)
            for dim in [self.ids[:-1],np.zeros_like(self.ids),self.ids+1]:
                with self.assertRaises(ValueError):Resident(self.cr,self.words,layout,self.meta,dim)
    def test_stream(self):
        from unittest.mock import patch
        import judge_lanes as judge
        from contextlib import redirect_stdout
        from io import StringIO
        out=StringIO()
        self.meta.update(seconds=1.,peak_kib=3)
        base=sha(self.words)
        def read(path):
            self.assertEqual(path,'targets.json')
            return self.meta
        pool=self.words.copy()
        with patch.dict(os.environ,{'MODEL':'unused'}), patch.multiple(measure,ROOT=base,LOCAL=base,IDS=self.ids,
             selected=lambda:(self.files,self.meta['packets']),read=read,library=lambda _:self.cr,
             full_head=lambda _:pool),redirect_stdout(out):
            measure.main()
        self.assertTrue(np.array_equal(pool,self.words))
        records=list(map(json.loads,out.getvalue().splitlines()))
        records[-1]['peak_kib']=records[-1]['peak_kib']//1024 if sys.platform=='darwin' else records[-1]['peak_kib']
        result=judge.score(self.meta,records,base,pool.size)
        self.assertEqual(result['states_verified'],200)
        self.assertEqual(result['statistics']['compact']['peel_ns']['n'],10)
        records[6]['reads'][0]['sha']='bad'
        with self.assertRaises(ValueError):judge.score(self.meta,records,base,pool.size)
    def test_all_words(self):
        x=np.arange(65536,dtype=np.uint32)
        accepted=x[(x&0x7000)==0x3000]
        self.assertEqual(len(accepted),8192)
        y=np.concatenate([accepted^(flag<<12) for flag in range(8)])
        self.assertTrue(np.array_equal(np.sort(y),x))
        for i in range(8):
            self.assertTrue(np.array_equal((y[i*8192:(i+1)*8192]&0x8fff)|0x3000,accepted))

if __name__=='__main__':unittest.main()
