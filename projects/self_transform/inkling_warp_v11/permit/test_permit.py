"""Generated margins only. A perfect reader succeeds despite the additive certificate."""
import unittest
import copy
import count,score,certify,make
class Cases(unittest.TestCase):
    def setUp(self):
        self.rows=make.records()
        self.margins=[];self.text=[]
        for row in self.rows:
            def m(key,pos):return dict(id=row['id'],arm=key,margin=1 if pos else -1)
            if row['split']=='fit':
                self.margins.append(m('q16',False))
                continue
            cell=[int(v) for v in row['cell']]
            for key in count.SCALE:self.margins.append(m(key,True))
            y=[False,cell[0],sum(cell[1:])>=2,*cell[1:]]
            self.margins.extend(m(key,v) for key,v in zip(count.EXTRA,y))
            self.text.extend(m(key,row['gold']=='YES') for key in count.LEXICAL)
    def test_perfect(self):
        result=count.grade(self.rows,self.margins,self.text)
        self.assertEqual(result['readers']['two']['correct'],32)
        self.assertEqual(result['readers']['four']['complete_pairs'],16)
        self.assertEqual(result['arms']['role_contrast']['ordered'],16)
        self.assertEqual(result['arms']['q16']['complete_pairs'],0)
        self.assertEqual(len(score.TASKS),4)
    def test_missing(self):
        with self.assertRaises(AssertionError):count.grade(self.rows,self.margins[:-1],self.text)
        with self.assertRaises(AssertionError):count.grade(self.rows,self.margins,self.text+self.text)
    def test_cert(self):
        self.assertEqual(certify.certify('data.json')['complete_limit'],8)
        rows=[r for r in self.rows if r['split']=='val']
        rows[0]['gold']='NO' if rows[0]['gold']=='YES' else 'YES'
        with self.assertRaises(AssertionError):certify.clean(rows)
if __name__=='__main__':unittest.main()
