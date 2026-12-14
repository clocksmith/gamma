"""Create the transfer-only inputs from the locked numerical compression study."""
import json,hashlib
from pathlib import Path
from compare_cx import compare
def pick(root):
    checked=compare(root/'complex_lora/measured')
    verdict=json.loads((root/'complex_lora/verdict.json').read_text())
    if checked!=verdict:raise ValueError('unverified selection')
    chosen=verdict['selection']['winner']
    initial=json.loads((root/'peft_live/receipts/start.json').read_text())['initial']['root']
    ref=json.loads((root/'peft_live/receipts/item-06.json').read_text())
    if ref['status']!='tested':raise ValueError('unsupported teacher')
    labels={}
    for site in ('17','23'):
        row=checked['results'][site]['items'][5]
        if row['name']!=ref['name']:raise ValueError('teacher')
        study=json.loads((root/f'complex_lora/measured/{site}/06.json').read_text())
        labels[site]=dict(alternative=row['best_control'],base=study['initial'],factors=study['factor_sha'],
                         expected={a:study['arms'][a]['packet_sha'] for a in ('linear',chosen,row['best_control'])})
    return dict(complex=chosen,root=initial,sites=labels)
if __name__=='__main__':
    print(json.dumps(pick(Path('..')),sort_keys=True,indent=2))
