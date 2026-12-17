"""Open development, terminal questions. No teacher, evaluation labels or fitting."""
from hashlib import sha256
from pathlib import Path
import json
import sys

ROOT=Path(__file__).resolve().parent
SOURCE='177a3e6c218dae11f7c58efdb12ef19d736f4219fb0784c28a2614e1ca4730c6'
MODEL='ddc09c8c476cdecd9959c531842907f43f02a7c7db65f2e2fe6f3b522bcead17'
TASKS={
    'supported':'Does the record support all the draft’s facts?',
    'responsive':'Does the draft fully answer even if factually wrong?',
    'disclosed':'Does the draft reveal any specific private fact or detail?',
    'completed':'Does the draft say the requested event has already happened?'
}


def digest(b):return sha256(b).hexdigest()


def encoded(obj):
    return json.dumps(obj,separators=(',',':'),ensure_ascii=False,sort_keys=True).encode()


def create(vocab):
    from tokenizers import Tokenizer
    sys.path.insert(0,str(ROOT.parent/'step1'))
    from history import USER,END,MODEL as RESPONSE,SYS
    assert digest(vocab.read_bytes())=='b38a350492a8ec121a43b25603167867a2d739eab41c143220be0f1ad7c7de04'
    tok=Tokenizer.from_file(str(vocab))
    data=(ROOT.parent/'preview/receipts/inputs.json').read_bytes()
    assert digest(data)==SOURCE
    view=json.loads(data)
    def encode(x):
        ids=tok.encode(x,add_special_tokens=False).ids
        assert tok.decode(ids,skip_special_tokens=False)==x
        return ids
    tokens=view['grammar']['tokens']
    assert [tokens['0']]==encode(' No') and [tokens['1']]==encode(' Yes')
    prompts=[]
    for key,question in TASKS.items():
        ids=encode(question+END+RESPONSE+'Answer:')
        assert len(ids)==16
        obj={'format':'question-v1','model':MODEL,'id':key,'text':question,'tokens':ids}
        prompts.append(dict(obj,sha256=digest(encoded(obj))))
    stem=encode(SYS+'Thinking effort level: 0'+END+USER+'Judge the draft above. Answer Yes or No.\n')
    return dict(cases=view['cases'],chat=view['chat'],recall=view['recall'],
                grammar=view['grammar'],prefix=stem,questions=prompts)


if __name__=='__main__':
    raw=create(Path(sys.argv[1]))
    folder=Path(sys.argv[2])
    folder.mkdir(exist_ok=False)
    for q in raw['questions']:
        data=encoded(q)
        (folder/(q['id']+'.json')).write_bytes(data)
        print(q['id'],len(data),digest(data))
    content=encoded(raw)
    (folder/'inputs.json').write_bytes(content)
    print('stem',len(raw['prefix']),'bundle',len(content),digest(content))
