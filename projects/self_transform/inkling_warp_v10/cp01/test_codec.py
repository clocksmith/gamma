import unittest
import cp01_codec as c

def args(total):
    prefix=list(range(total-8))
    return ([prefix+[200057-i] for i in range(8)],[1,0]*4,(146946,145914),[-32768,32767]*16,list(range(8)),bytes(32))
class Codec(unittest.TestCase):
    def test_budget(self):
        self.assertEqual((c.HEADER.size,c.META.size),(48,99))
        for count,size in [(105,400),(114,420),(115,422),(155,512)]:
            blob=c.encode(*args(count))
            self.assertEqual(len(blob),size)
            self.assertEqual(c.decode(blob,bytes(32))[:-1],args(count))
        for n in [156,170]:
            with self.assertRaises(ValueError):c.encode(*args(n))
    def test_mutations(self):
        blob=c.encode(*args(97))
        for i,x in enumerate(blob):
            with self.assertRaises(ValueError):c.decode(blob[:i]+bytes([x^1])+blob[i+1:],bytes(32))
        with self.assertRaises(ValueError):c.decode(blob,bytes([1])*32)
        for test in [blob[:-1],blob[:-16]+b'\0']:
            with self.assertRaises(ValueError):c.decode(test+c.sha256(test).digest()[:16],bytes(32))
    def test_backrefs(self):
        a=args(170)
        for s in a[0]:s[:-1]=[1]*162
        blob=c.encode(*a,refs=True)
        self.assertEqual(c.decode(blob,bytes(32))[:-1],a)
        a[0][1][0]=c.VOCAB
        with self.assertRaises(ValueError):c.encode(*a,refs=True)
