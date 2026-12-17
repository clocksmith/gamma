import unittest
from history import encode, decode, detach_check, vote, rule, CLOSE


class Profile(unittest.TestCase):
    def test_scope(self):
        schema=bytes(32)
        bank={i:encode(schema,i,[(i,CLOSE)]*3) for i in range(32)}
        detach_check(schema,bank)
        for h,i,b in [(schema,1,bank[0]),(bytes(range(32)),1,bank[1]),
                      (schema,1,bank[1][:-1]+bytes([bank[1][-1]^1]))]:
            with self.assertRaises(ValueError):
                decode(h,i,b)

    def test_keep_when_supported(self):
        self.assertEqual(vote([1,1,1,1,2,3],3,range(38),"unsupported"),(3,False))
        self.assertEqual(vote([1,1,1,2,2,2],3,range(38),"unsupported"),(3,False))
        self.assertEqual(vote([1,1],3,range(38),"unsupported"),(3,False))

    def test_first_wins(self):
        pairs=[(1,2)]*4+[(2,1)]*2
        self.assertEqual(rule(pairs,3,4,[1,2,4,CLOSE],"unsupported"),("first",1,False))
        self.assertEqual(rule(pairs,3,4,[1,2,4,CLOSE],"unanimous"),("first",3,False))
        self.assertEqual(rule(pairs,1,4,[2,4,CLOSE],"unanimous"),("second",2,False))

    def test_stop_only(self):
        self.assertEqual(rule([(3,4)]*6,3,CLOSE,[CLOSE],"unsupported"),("first",3,True))
        self.assertEqual(rule([(3,CLOSE)]*6,3,4,[4,CLOSE],"unsupported"),("second",CLOSE,False))


if __name__=="__main__":
    unittest.main()
