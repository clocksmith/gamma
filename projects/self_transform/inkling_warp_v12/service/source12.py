"""Banking77 access. Write hashes from pinned upstream files. Development runs never load assessment messages."""
from __future__ import annotations
import json,sys,csv,io,hashlib
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

SRC='https://raw.githubusercontent.com/PolyAI-LDN/task-specific-datasets/57ec275d8078af65b7731c2a98be812d844a6d6b/banking_data'
PINS={
    'train.csv':'b06e26ac675513959a63135f11b94ea7786ed02da65db93a5650d8838cbc664b',
    'test.csv':'d12d6e3bc4c3103966ae786dc435913c0c563dfa328f5a3646d0e62cfeeb474d',
    'categories.json':'53261da888122daf2d120d925458631d9619e15d82e56052e7a42e535ce32b63'}
TOKENIZER='b38a350492a8ec121a43b25603167867a2d739eab41c143220be0f1ad7c7de04'
TASKS=('channel','state')
GROUPS=('pending_card_payment','declined_card_payment',
        'pending_top_up','top_up_failed',
        'pending_cash_withdrawal','declined_cash_withdrawal',
        'pending_transfer','declined_transfer')
CODES=(32,33,34,35)
RULE=('For card payments or top-ups use A when pending, B when declined or failed. '
      'For cash withdrawals or transfers use C when pending, D when declined or failed.\n')
PREFIX=('<|message_system|><|content_text|>Thinking effort level: 0<|end_message|>'
        '<|message_user|><|content_text|>Route each support request. Reply with the letter A, B, C or D only.\n')
AFTER='<|end_message|><|message_model|><|content_text|>'


def need(v,k):
    if not v:raise ValueError(k)


def digest(x):
    return hashlib.sha256(x).hexdigest()


def pin(x):
    return digest(json.dumps(x,sort_keys=True,separators=(',',':')).encode())


def strict(path,name):
    raw=(Path(path)/name).read_bytes()
    need(digest(raw)==PINS[name],'file digest')
    return raw.decode('utf-8')


def code(cell):
    return (cell//4)*2+cell%2


def label(z,task):
    return z>>1 if task=='channel' else z&1 if task=='state' else z


def form(tok,text,context=''):
    ids=tok.encode(PREFIX+context+'Request: '+text+AFTER,add_special_tokens=False).ids
    need(len(ids)<512,'context')
    return ids


def canonical(s):
    return ''.join(c for c in s.casefold() if c.isalnum())


def group(folder,part):
    return list(csv.DictReader(io.StringIO(strict(folder,part+'.csv'))))


def prepare(folder,tk):
    from tokenizers import Tokenizer
    need(digest(Path(tk).read_bytes())==TOKENIZER,'tokenizer')
    tok=Tokenizer.from_file(str(tk))
    need([tok.encode(x).ids[0] for x in 'ABCD']==list(CODES) and
         all(len(tok.encode(x).ids)==1 for x in 'ABCD'),'letter IDs')
    need(set(GROUPS)<=set(json.loads(strict(folder,'categories.json'))),'groups')
    train,test=[group(folder,k) for k in ('train','test')]
    need((len(train),len(test))==(10003,3080),'counts')
    freq=Counter(canonical(r['text']) for r in train+test)
    parts={'channel':[], 'state':[], 'dev':[]}
    blind=[]
    eligible={}
    for part,rows in [('train',train),('test',test)]:
        pools=[[] for _ in GROUPS]
        for j,r in enumerate(rows):
            if r['category'] not in GROUPS:continue
            k=GROUPS.index(r['category'])
            text=r['text']
            if freq[canonical(text)]>1 or not canonical(text) or '<|' in text:continue
            ids=form(tok,text)
            if len(ids)>96:continue
            pools[k].append((digest(('IW12/service/'+text).encode()),j,pin(ids),len(ids)))
        eligible[part]=[len(p) for p in pools]
        for k,pool in enumerate(pools):
            need(len(pool)>=24,'cell headroom')
            for j,(sha,row,inp,n) in enumerate(sorted(pool)[:24]):
                partkey=tuple(parts)[j//8] if part=='train' else 'test'
                entry=dict(index=row,sha=inp,length=n,gold=label(code(k),partkey))
                bank=parts[partkey] if part=='train' else blind
                bank.append(entry)
    # The learner receives the random order, original index and the single bit for its task.
    for k,v in parts.items():v.sort(key=lambda r:digest((k+r['sha']).encode()))
    blind.sort(key=lambda r:digest(('independent'+r['sha']).encode()))
    lengths={k:len(v) for k,v in parts.items()}
    need(set(lengths.values())=={64} and len(blind)==192,'sizes')
    all_sha=[v['sha'] for bank in [*parts.values(),blind] for v in bank]
    need(len(set(all_sha))==384,'collision')
    return dict(source=SRC,pins=PINS,tokenizer=TOKENIZER,eligible=eligible,parts=parts,
                blind=dict(n=len(blind),sha=pin(blind)),protocol=pin([PREFIX,RULE,AFTER,GROUPS]))


@dataclass(frozen=True)
class Question:
    idx:int
    ids:tuple
    y:int
    text:str


def subset(data,folder,tok,name):
    need(name in ('channel','state','dev'),'development only')
    records=group(folder,'train')
    rows=[]
    for r in data['parts'][name]:
        text=records[r['index']]['text']
        ids=form(tok,text)
        need(pin(ids)==r['sha'] and len(ids)==r['length'],'tokenization')
        rows.append(Question(r['index'],tuple(ids),r['gold'],text))
    return rows


if __name__=='__main__':
    print(json.dumps(prepare(*sys.argv[1:]),indent=1,sort_keys=True))
