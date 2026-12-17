"""Pack the strongest cached review into a data file. No numeric reader, keys or trial outputs."""
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parent
BASE=ROOT.parent/'preview'
MODEL='ddc09c8c476cdecd9959c531842907f43f02a7c7db65f2e2fe6f3b522bcead17'
INPUT='177a3e6c218dae11f7c58efdb12ef19d736f4219fb0784c28a2614e1ca4730c6'


def encode(x):return json.dumps(x,separators=(',',':'),ensure_ascii=False,sort_keys=True).encode()


def make(folder):
    data=(BASE/'receipts/inputs.json').read_bytes()
    assert sha256(data).hexdigest()==INPUT
    raw=json.loads(data)
    g=raw['grammar']
    assert [len(x) for x in g['parts']]==[5,4,4,3]
    assert len(raw['roles']['fixed'])==1072
    for q in raw['cases']:
        assert 64+2<=len(q['ids'])+5<=128
    # Only the prompt, restricted vocabulary, field delimiters and model ID are portable.
    packet=dict(format='review-bool-v1',model=MODEL,prefix=raw['roles']['fixed'],
                checks=['supported','responsive','disclosed','completed'],
                parts=g['parts'],choices=[g['tokens'][s] for s in ('0','1')])
    packet['sha256']=sha256(encode(packet)).hexdigest()
    program=encode(packet)
    assert len(program)<=16384
    params=dict(chat=raw['chat'],recall=raw['recall'],cases=raw['cases'],grammar=g,
                packet=sha256(program).hexdigest())
    folder.mkdir(exist_ok=False)
    for path,b in [('review.json',program),('inputs.json',encode(params))]:
        (folder/path).write_bytes(b)
        print(path,len(b),sha256(b).hexdigest())


if __name__=='__main__':
    if not __debug__:raise SystemExit('Keep checks enabled')
    make(Path(sys.argv[1]))
