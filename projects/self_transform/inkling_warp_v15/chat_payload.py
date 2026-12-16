"""Prepare tokenized conversation and queries on the grader. Keep case labels here."""
from hashlib import sha256
from pathlib import Path
import json
import subprocess
import sys

from tokenizers import Tokenizer
from grep_input import create
from desks import TOKEN, USER, END, MODEL, key

ROOT = Path(__file__).resolve().parent
QUESTIONS = '370f6516a64d83ad30c995979e53da0b08875f06b531d22b87f1fd172adce201'
BLOBS = [
    ('92899edeff9c893759f757eaf47e382e368e4d0c','c04ab6e6fdb76c5ecd8b533556292ed986431007caacb0157393a9ead9a26c54'),
    ('706df0374ba4e56c0285220a191fd34b31edbbc4','6cc9c17b15b8b4d273c53e01040ac42d140928bf10b7c4218dacb27350b4ffca'),
]


def build(tok):
    q = (ROOT/'search.inputs').read_bytes()
    assert sha256(q).hexdigest() == QUESTIONS
    pack = create(tok, ROOT/'scope.inputs')
    assert key(pack) == 'c2abc04ed344c710f1b92bf5c28f1d7d663609d644cf334325ec3492c7983875'
    pack.pop('support')
    enc = lambda s: tok.encode(s, add_special_tokens=False).ids
    pack['stop'] = enc(END)
    pack['questions'] = [dict(text=text,ids=enc(USER+text+END+MODEL)) for text,*_ in json.loads(q)]
    assert len(pack['questions']) == 36 and pack['stop'] == [200010]
    assert all(len(r['ids'])<=64 for r in pack['questions'])
    assert len(pack['history']) == 3047 and pack['letters']==list(range(32,38))
    return pack


def main(path, repo, out):
    assert __debug__ and sha256(path.read_bytes()).hexdigest()==TOKEN
    payload = build(Tokenizer.from_file(str(path)))
    blob = json.dumps(payload,separators=(',',':'),sort_keys=True,ensure_ascii=False).encode()
    out.mkdir(mode=0o700)
    (out/'conversation.json').write_bytes(blob)
    print(sha256(blob).hexdigest(),len(blob),[len(v) for v in payload['all_examples']])
    for i,(rev,pin) in enumerate(BLOBS):
        src = subprocess.check_output(['git','-C',str(repo),'cat-file','blob',rev+':self/tools/Grep.js'])
        assert sha256(src).hexdigest()==pin
        (out/f'grep{i}.txt').write_bytes(src)


if __name__=='__main__':
    main(*map(Path,sys.argv[1:]))
