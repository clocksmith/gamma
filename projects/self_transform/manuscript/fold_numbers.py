"""Recover the output-map comparison from the fixed witness and exact integer checks."""
from pathlib import Path
from fractions import Fraction
import json
import runpy


def fold_values():
    root=Path('../inkling_warp_v11/fold')
    def data(stem):
        return json.loads((root/(stem+'.json')).read_text())
    trial,gram,check=data('initial'),data('gram'),data('independent')
    assert trial['initial']==check['initial']==trial['inverse']['sha']==check['inverse']
    assert trial['active']['sha']==check['active']==trial['reference']
    assert all(check[key]==v for key,v in trial['exact'].items()) and check['verified']
    assert check['words']==64*2304 and check['gram_entries']==64**2
    pre=runpy.run_path(str(root/'bound.py'))['check'](trial)
    assert pre['criterion_pass'] and trial['all_actions_supported']
    cert=runpy.run_path(str(root/'gram.py'))['cert'](gram,trial)
    assert cert==data('certificate')
    ranks=cert['ranks']
    assert ranks['62']['exceeds_fold'] and not ranks['63']['exceeds_fold']
    assert Fraction(cert['eigenvalue_uncertainty_upper']) < Fraction(1,10**9)
    def row(r):
        bounds=ranks[str(r)]
        lo=100*bounds['lower']
        hi=100*bounds['upper']
        assert f'{lo:.2f}'==f'{hi:.2f}'
        return f'{lo:.2f}'
    defect=Fraction(int(check['deviation_num']),64*2**34*567)
    return dict(foldPacket=f"{trial['packet_bytes']:,}",foldError=f'{100*float(defect)**.5:.2f}',
                foldBook=f"{trial['dictionary_bytes']:,}",foldRank4=row(4),foldRank8=row(8),
                foldRank15=row(15),foldRank62=row(62),foldBase=row(0),
                foldMin=f"{trial['span'][0]:,}",foldMax=f"{trial['span'][1]:,}")
