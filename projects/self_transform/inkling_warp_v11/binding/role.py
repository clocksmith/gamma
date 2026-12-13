"""Use a transparent text rewrite to tag the queried entity before text classification."""
import json, re
from pathlib import Path
from lexical import predict

def canon(text):
    scene,name=text.rsplit(' Decide for ',1)
    name=name.removesuffix('.')
    # Recognize capitalized proper names from this study's public naming convention.
    rx=r'\b(?:Red|Blue|East|West|Black|White|North|South)\b'
    names=set(re.findall(rx,scene))
    assert len(names)==2 and name in names
    return re.sub(rx,lambda m:'TARGET' if m.group()==name else 'OTHER',scene)

def main():
    data=json.loads(Path('data.json').read_text())
    for task in ('S1','S2','S3','S4'):
        fit=[dict(text=canon(r['text']),gold=r['gold'],pair=r['pair']) for r in data if r['task']==task and r['split']=='fit']
        val=[r for r in data if r['task']==task and r['split']=='val']
        pred=predict(fit,[canon(r['text']) for r in val])
        for k,v in pred.items():
            for r,y in zip(val,v):
                print(json.dumps(dict(id=r['id'],arm='role_'+k,margin=round(float(y),10)),allow_nan=False))

if __name__=='__main__':main()
