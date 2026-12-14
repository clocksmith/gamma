import unittest
from semantics import *

CODE='fn parcel(a: i32,b:i32): i32 {if (a<b) { return a+2; } else { return b-1; }}'
class Checks(unittest.TestCase):
    def test_syntax(self):
        for s in [CODE,'fn parcel(a,b){let r=b-1; if (b > a) {return (2+a);} return r;}']:
            self.assertTrue(grade('parcel',s,True)['pass_raw'])
            self.assertFalse(grade('parcel',s,False)['pass_raw'])
            out=grade('parcel','\x60\x60\x60hemlock\n'+s+'\n\x60\x60\x60',True)
            self.assertFalse(out['pass_raw'])
            self.assertTrue(out['pass_normalized'])
        for s in ['fn x(a,b){return a;}',CODE+' return;',CODE+';',CODE.replace('a+2','f(a)'),
                  CODE.replace('a+2','c+2'),CODE.replace('b-1','b+1'),CODE.replace('a<b','a<=b'),
                  CODE.replace('a+2','a+++2'),CODE.replace('b-1','b-1; shell(a)')]:
            self.assertFalse(grade('parcel',s,True)['pass_raw'])
        self.assertEqual(hem('parcel',CODE.replace('a<b','a<=b'))['grid'],306)

    def test_typed(self):
        good='{"edits":[{"new":1,"kind":"abc"}]}'
        g=parsed(good)
        self.assertTrue(typed(g,'{"edits": [{"kind":"abc","new":1}]}')['exact'])
        self.assertTrue(typed(g,'{"new":1,"kind":"abc"}')['body'])
        for x in ['true','"1"','1.0','NaN','1,"new":1']:
            self.assertFalse(typed(g,good.replace('1',x))['exact'])
        self.assertFalse(typed(g,good[:-1]+',"edits":[]}')['grammar'])


if __name__=='__main__':unittest.main()
