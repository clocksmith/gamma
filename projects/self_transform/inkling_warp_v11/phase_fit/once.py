"""Take a Python snapshot of the native solver result arrays once after
optimization. No change to how a solver is created, run or queried."""
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import json,sys
from scipy.optimize._highspy import _highs_wrapper as interface
import choose

Native=interface._h._Highs


class FetchOnce:
    def __init__(self,*args,**kwargs):
        self.native=Native(*args,**kwargs)
    def __getattr__(self,key):
        return getattr(self.native,key)
    def getSolution(self):
        z=self.native.getSolution()
        return SimpleNamespace(**{k:getattr(z,k) for k in
            ('col_dual','row_dual','col_value','row_value')})
    def getBasis(self):
        return SimpleNamespace(col_status=self.native.getBasis().col_status)


def check():
    from scipy.optimize import linprog,milp
    import numpy as np
    fns=[lambda:linprog([-1.,-1.,2.],A_eq=[[1,2,1]],b_eq=[4.],bounds=(0,None),method='highs-ds',
                            options={'threads':1}),
         lambda:milp([-1.,1.],integrality=1,bounds=choose.opt.Bounds([0,1],[5,3]),options={'threads':1})]
    for run in fns:
        a=run()
        with patch.object(interface._h,'_Highs',FetchOnce):
            b=run()
        choose.need(a.success and b.success and np.array_equal(a.x,b.x) and a.fun==b.fun)
        for v in ['eqlin','ineqlin','lower','upper']:
            if v in a:
                for k in ('marginals','residual'):
                    choose.need(np.array_equal(a[v][k],b[v][k]))


def compare():
    from hashlib import sha256
    history=sorted(Path('interrupted/prices').glob('*.json'))
    choose.need(len(history)==30)
    records=[]
    for item in history:
        a,b=[json.loads(x.read_bytes()) for x in [item,Path('prices')/item.name]]
        left,right=[{k:v for k,v in data.items() if k not in ('peak','seconds')} for data in (a,b)]
        choose.need(left==right)
        records.append(dict(name=item.stem,same=sha256(json.dumps(left,sort_keys=True).encode()).hexdigest(),
                            first=a['seconds'],second=b['seconds']))
    report=choose.read('trial.json')
    choose.need(report['seconds']+300<3600)
    print(json.dumps(dict(completed=30,repeated=records,first_time_charge=300,
                          total_charge=report['seconds']+300),indent=1,sort_keys=True))


if __name__=='__main__':
    if sys.argv[1:]==['--run']:
        check()
        with patch.object(interface._h,'_Highs',FetchOnce):
            choose.main()
    elif sys.argv[1:]==['--check']:check()
    else:compare()
