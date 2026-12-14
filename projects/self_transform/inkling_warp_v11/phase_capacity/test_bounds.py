"""Independent bounds using base-ten interval arithmetic and a direct covering test."""
from decimal import Decimal,localcontext,ROUND_FLOOR
from itertools import product
import json,unittest
from pathlib import Path
import audit,blocks


class Check(unittest.TestCase):
    def test_alphabet(self):
        for n,r in enumerate((2,5,16),start=1):
            for forbidden in product(range(4),repeat=n):
                pools=[[i for i in range(4) if i!=v] for v in forbidden]
                labels=set(map(blocks.tag,product(*pools)))
                self.assertEqual(labels,set(range(r)))

    def test_growth(self):
        m=1
        controls=[0,0]
        with localcontext() as ctx:
            ctx.prec=80
            for p,q in enumerate(blocks.bound(),start=1):
                m=max(7 if p==4 else 1,m+m//3+int(m%3!=0))
                self.assertEqual(q['minimum'],m)
                tops=4**p//m
                self.assertEqual(q['choices'],tops)
                for j,(choice,key) in enumerate([(tops,'unrestricted'),(1<<(tops.bit_length()-1),'binary')]):
                    controls[j]=max(controls[j],Decimal(choice).ln()/Decimal(2).ln()/p)
                    for count in [123456,311427072]:
                        val=controls[j]*count/8
                        if abs(val-val.to_integral_value())<Decimal('1e-60'):val=val.to_integral_value()
                        x=int(val.to_integral_value(rounding=ROUND_FLOOR))
                        self.assertEqual(audit.cap(*q[key],count),(x,x))


if __name__=='__main__':unittest.main()
