import unittest,json
from pathlib import Path
from geometry.check import verify
class Certificates(unittest.TestCase):
    def setUp(self):
        self.proof=json.loads(Path('geometry/proofs.json').read_text())
        self.rows=json.loads(Path('data.json').read_text())
        self.p=self.proof['S1']['complete']
    def reject(self):
        with self.assertRaises(ValueError):verify(self.rows,self.proof)
    def test_missing_upper_bound(self):
        self.p['cuts'].clear()
        self.reject()
    def test_signed_cut(self):
        self.p['cuts'][0][0][2]=-1
        self.reject()
    def test_bad_combination(self):
        self.p['cuts'][0][0][2]+=1
        self.reject()
    def test_zero_vector(self):
        self.p['weights']=[0]*3
        self.reject()
    def test_zero_contradiction(self):
        self.p['cuts'].append([])
        self.reject()
