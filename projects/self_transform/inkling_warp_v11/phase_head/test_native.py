"""Generated inputs only. The decision experiment never sees these weights."""
import hashlib
import struct
import unittest

import numpy as np
from actor import Actor,rows_hash
from turns import NATIVE,EXTRA,SLOTS,perms,turn_recipe,stride,states_of,pack,unpack,encode,external,book
from shell import Orbit,fp
from witness import witness


def toy():
    # A non-symmetric, square-count lookup with a positive-width tail.
    return Orbit(22,cutoff=(0,struct.pack('<IHHIHH',0,0,0,0,15232-1024,4096)))


class TurnTests(unittest.TestCase):
    def setUp(self):
        self.rng=np.random.default_rng(53)
        self.ids=[2,3,1]
        self.grid=toy()
        p=self.rng.integers(0,256,(4,2304),dtype='<u2')
        h=self.rng.integers(104,108,(4,2304),dtype='<u2')
        self.raw=((p&127)|(h<<7)|((p>>7)<<15)).astype('<u2')
        self.initial=rows_hash(self.raw,self.ids)
        self.states=states_of(self.raw[self.ids])

    def test_quarters(self):
        x=np.arange(8,dtype='<u2')*2000
        x[2]|=32768
        for k in range(256):
            y=x.copy()
            for i,j,n in turn_recipe(k):
                for unused in range(n):
                    y[i],y[j]=y[j]^32768,y[i]
            m,s=perms()
            np.testing.assert_array_equal(y,x[m[k]]^s[k])

    def test_words(self):
        for name in NATIVE+EXTRA:
            b=stride(name)
            # Exercise all 256 action bytes on each row.
            a=np.arange(3*SLOTS).astype('u1').reshape(3,-1)
            cmd=a if b==8 else ((a[:,:,None]>>(np.arange(4)*2))&3).astype('u1').reshape(3,-1)
            packet=pack(self.initial,self.ids,name,cmd)
            self.assertEqual(len(packet),64+3*288)
            np.testing.assert_array_equal(unpack(self.initial,self.ids,name,packet),cmd)
            mat=book(self.grid,self.states,name)
            v=mat[np.arange(3)[:,None],np.arange(cmd.shape[1]),cmd].reshape(3,-1)
            if name in EXTRA:
                np.testing.assert_array_equal(v,external(cmd,name))
                continue
            act=encode(self.grid,self.states,cmd,name)
            expect=hashlib.sha256(act).hexdigest()
            np.testing.assert_array_equal(v.view('<u4'),fp(act).view('<u4'))
            m=Actor(self.raw,self.ids,self.grid)
            args=(name,self.initial,hashlib.sha256(packet).hexdigest(),expect)
            m.run(*args,wire=packet)
            np.testing.assert_array_equal(self.raw[self.ids],act)
            cert=witness(self.raw,self.ids,name,self.grid.pref)
            self.assertEqual(cert['root'],self.initial)
            self.assertEqual(cert['program'],args[2])
            # New object obtains only the format and the installed tensor.
            decode=Actor(self.raw,self.ids,self.grid,active=name)
            pin,back=decode.transition(name)
            self.assertEqual(back,packet)
            self.assertEqual(pin,self.initial)
            self.assertEqual(decode.run(*args)[0],packet)
            self.assertEqual(rows_hash(self.raw,self.ids),self.initial)

    def test_reject(self):
        for invalid in ([1,1],[-1],[7],[]):
            with self.assertRaises(ValueError):
                Actor(self.raw,invalid,self.grid)
        name='phase'
        cmd=self.rng.integers(0,4,(3,1152),dtype='u1')
        packet=pack(self.initial,self.ids,name,cmd)
        code=hashlib.sha256(packet).hexdigest()
        m=Actor(self.raw,self.ids,self.grid)
        wrong=packet[:-1]+bytes([packet[-1]^8])
        for blob in [wrong,packet[:-1],packet]:
            with self.assertRaises(ValueError):
                m.run(name,self.initial,code,'0'*64,blob)
            self.assertEqual(rows_hash(self.raw,self.ids),self.initial)
        self.raw[self.ids[-1],-1]=0
        invalid=rows_hash(self.raw,self.ids)
        blob=pack(invalid,self.ids,name,cmd)
        with self.assertRaises(ValueError):
            m.run(name,invalid,hashlib.sha256(blob).hexdigest(),'0'*64,blob)
        self.assertEqual(rows_hash(self.raw,self.ids),invalid)


if __name__=='__main__':
    unittest.main()
