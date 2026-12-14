"""Pre-existing logit identities common to the two full-graph runs."""
from pathlib import Path
import json

def read(f):return json.loads(Path(f).read_text())
def expected():
    public=Path('../peft_live/receipts')
    parcel=Path('../complex_turn/observed')
    initial=read(public/'start.json')
    result=dict(base=initial['initial']['root'],common={'0':initial['base']['sha']},shift={})
    for j in range(1,10):
        result['common'][str(j)]=read(public/f'item-{j:02d}.json')['published']['sha']
    for j,arm in [(0,'base'),(6,'teacher')]:
        result['shift'][str(j)]=read(parcel/(arm+'.json'))['rounds'][0]['logit_sha']
    return result

if __name__=='__main__':print(json.dumps(expected(),indent=2,sort_keys=True))
