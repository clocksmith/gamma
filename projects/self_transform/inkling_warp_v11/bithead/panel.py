"""Choose the panel without model outputs. Keep train/selection separate from evaluation."""
import hashlib
import json
import string
import sys
import unicodedata
from collections import Counter
from pathlib import Path

CODES = string.ascii_uppercase + string.ascii_lowercase + string.digits + '+/'
IDS = list(range(32, 58)) + list(range(64, 90)) + list(range(15, 25)) + [10, 14]
SOURCES = {
    'train': 'e54fe8f5d6454a158cf26135d588ebee73cc4c28b37ba78131d6e65ab1d16e92',
    'val': 'a76479332bd85f120290bf988d917c123987cc0ed1fd1b1aca8c779e80b133cd',
}
TOKENIZER = 'b38a350492a8ec121a43b25603167867a2d739eab41c143220be0f1ad7c7de04'
SYSTEM = 'Route the customer request to its destination. Output one case-sensitive desk code.'
RETENTION = 'Answer the question with YES or NO only.'


def digest(raw):
    return hashlib.sha256(raw if isinstance(raw,bytes) else raw.encode()).hexdigest()


def key(text):
    return ''.join(c for c in unicodedata.normalize('NFKC', text).casefold() if c.isalnum())


def question(text, system=SYSTEM):
    return (f'<|message_system|><|content_text|>{system}<|end_message|>'
            '<|message_system|><|content_text|>Thinking effort level: 0<|end_message|>'
            f'<|message_user|><|content_text|>{text}<|end_message|><|message_model|><|content_text|>')


def source_data(folder):
    tables = {}
    for part, pin in SOURCES.items():
        raw = (Path(folder)/(part+'.json')).read_bytes()
        if digest(raw) != pin:
            raise ValueError('wrong CLINC source '+part)
        tables[part] = json.loads(raw)
    return tables


def build(tables, excluded):
    # Exclude collisions with any other occurrence in either development source.
    counts = Counter(key(q) for rows in tables.values() for q, _ in rows)
    intents = {t for _, t in tables['train']}
    assert len(intents)==150 and len(excluded)==26 and intents.issuperset(excluded)
    usable = Counter(y for q,y in tables['val'] if counts[key(q)]==1)
    eligible = [c for c in intents.difference(excluded) if usable[c]>=16]
    chosen = sorted(eligible, key=lambda y:digest('BF01-desk|'+y))[:64]
    assert len(chosen)==len(CODES)==len(IDS)==64
    panel = {'intents':chosen, 'codes':CODES, 'token_ids':IDS, 'source':SOURCES}
    for part, start, stop in [('fit',0,8), ('select',8,12), ('assess',0,16)]:
        split = 'val' if part=='assess' else 'train'
        rows = tables[split]
        selected = []
        for k,c in enumerate(chosen):
            pool = [j for j,(q,y) in enumerate(rows) if y==c and counts[key(q)]==1]
            indices = sorted(pool,key=lambda j:digest('BF01-request|%s|%s'%(split,j)))[start:stop]
            if len(indices)!=stop-start:
                raise ValueError((c,split,len(pool)))
            for j in indices:
                x = rows[j][0]
                selected.append([j,k,digest(x)])
        panel[part] = sorted(selected,key=lambda x:digest('BF01-order|%s|%d'%(split,x[0])))
    return panel


def sentences(tables,panel,part):
    split = 'val' if part=='assess' else 'train'
    out = []
    for i,y,pin in panel[part]:
        text,label = tables[split][i]
        assert digest(text)==pin and panel['intents'][y]==label
        out.append(text)
    return out


def load(folder):
    tables = source_data(folder)
    panel = build(tables, json.loads(Path('excluded.json').read_text()))
    return tables,panel


if __name__=='__main__':
    print(json.dumps(load(sys.argv[1])[1],ensure_ascii=False,separators=(',',':')))
