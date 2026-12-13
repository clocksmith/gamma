"""External arithmetic tests. The writer enters only the optional cross-check on artificial data."""
import hashlib,struct,unittest
import numpy as np
import independent_fields as i

def envelope(body,header):
    data=struct.pack('<4sBBBBHHHHQQ',*header)+body
    return data+hashlib.sha256(i.PREFIX+data).digest()

class Arithmetic(unittest.TestCase):
    def test_half_away(self):
        u=np.arange(-257,258)
        self.assertEqual(i.round_divide(u,64).tolist(),[int(np.sign(v))*((abs(int(v))+32)//64) for v in u])
        self.assertEqual(i.round_divide(np.array([1,-1],dtype='i8')*2**21,2**22).tolist(),[1,-1])
    def test_parity(self):
        tab=i.direct_table([0,1,12],[32,64,128])
        self.assertEqual(tab[:5].tolist(),[4,2,4,2,-1])
        self.assertEqual(tab[-1],2)
    def test_reject(self):
        packet=envelope(bytes(448),[b'WH01',1,6,17,23,2304,3072,4096,112,i.SEED,448])
        self.assertEqual(int(i.packet(packet,1)(3,4).sum()),0)
        for bad in (packet[1:],packet[::-1],packet[:-1]+bytes([packet[-1]^1]),
                    envelope(bytes(448),[b'WH01',1,6,17,23,2304,3072,4096,112,0,448])):
            with self.assertRaises(ValueError):i.packet(bad,1)
    def test_large_block(self):
        base=np.array([[-30000,0,7],[0,32767,5]],'<i2')
        scale=np.array([[1],[2]],'<f4')
        def add(lo,hi):return np.array([[1,2,3],[4,0,6]],'i4')[lo:hi]
        def over(lo,hi):return 1
        z=i.materialize(base,scale,[add,add])
        target=(base+2*add(0,2)).astype('<i2')
        self.assertEqual(z['codes'],hashlib.sha256(target.tobytes()+scale.tobytes()).hexdigest())
        self.assertEqual(z['compute'],hashlib.sha256((target*scale).tobytes()).hexdigest())
        self.assertEqual(z['changed'],5)
        with self.assertRaises(ValueError):i.materialize(base,scale,[over])
    def test_source(self):
        u,v=i.ROWS,i.COLS
        empty=bytes(172032)
        body=bytes(43040)
        head=(b'I801',1,22,17,23,u,v,4096,4,0,len(body))
        first=envelope(body,head)
        scale=np.ones((u,1),'f4')
        self.assertFalse(i.packet(first,0,empty,scale)(0,5).any())
        bad=envelope(b'\x01'+body[1:],head)
        with self.assertRaises(ValueError):i.packet(bad,0,empty,scale)
        with self.assertRaises(ValueError):i.packet(first,0,empty[1:],scale)

if __name__=='__main__':unittest.main()
