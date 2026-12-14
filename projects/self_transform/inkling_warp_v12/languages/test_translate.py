import unittest
from translate import measure


class Translation(unittest.TestCase):
    def test_positive(self):
        for s in ['def parcel(a,b):\n    if a < b:\n        return a+2\n    return b-1',
                  'def parcel(a:int,b:int)->int:\n    return a+2 if a<b else b-1',
                  '(define (parcel a b) (if (< a b) (+ a 2) (- b 1)))',
                  '(define (parcel a b) (if (not (>= a b)) (+ a 2) (- b 1)))']:
            r=measure('parcel',s,True)
            self.assertTrue(r['pass_semantic'])
            self.assertFalse(measure('parcel',s,False)['pass_semantic'])

    def test_negative(self):
        for s in ['(define (parcel x y) (if (< a b) (+ a 2) (- b 1)))',
                  '(define (parcel a b) (if (< a b) (+ a 2) (- b 1))) extra',
                  '(define (parcel a b) (if (= a b) (+ a 2) (- b 1)))',
                  'def parcel(a,b):\n    return g(a) if a<b else b-1',
                  'def wrong(a,b):\n    return a+2 if a<b else b-1',
                  'def parcel(a,b):\n    return a+2 if a<=b else b-1',
                  '@g\ndef parcel(a,b):\n    return a+2 if a<b else b-1']:
            self.assertFalse(measure('parcel',s,True)['pass_semantic'])


if __name__=='__main__':unittest.main()
