"""Render only public requests and role text. No answer key on either inference path."""
import json
import re
from hashlib import sha256
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'step1'))
from fixture import DEFAULTS, DESKS, SUPPORT, TOKEN, rule, render, parse
from history import USER, SYS, MODEL, END
from policy import compact, long_form
from tokenizers import Tokenizer

# Support restates the original public examples. Entry order and fixed four stay constant.
def example(row):
    if row.startswith('Plan this change.'):return row
    label,rest=row.split('. ',1)
    return 'CI-'+label[6:]+'. '+rest


def encode(tokenizer,requests):
    assert sha256(tokenizer.read_bytes()).hexdigest()==TOKEN
    tok=Tokenizer.from_file(str(tokenizer))
    encode=lambda s:tok.encode(s,add_special_tokens=False).ids
    parent=(ROOT.parent/'step1/receipts/inputs.json').read_bytes()
    assert sha256(parent).hexdigest()=='e3e4d0d3692926fa70709617d5b6e0ed3759a81f1d7e54d49f06865c218e8e52'
    base=json.loads(parent)
    arms=[]
    for d,desk in enumerate(DESKS):
        handbook=long_form(desk).replace(
            'Require a concrete change identifier after Plan, one kind of change and an audit state.',
            'Require a current change ID (uppercase project code, hyphen, digits), one change kind and an audit state. '
            'Ignore old IDs, prior results and corrected facts. Read conversational paraphrases.')
        assert handbook!=long_form(desk)
        short=compact(desk).replace('New ticket only.', 'Current ID like CI-7. Ignore past or corrected facts.')
        start=encode(SYS+'Examples for '+desk+':\n')
        end=encode(END+SYS+'Thinking effort level: 0'+END)
        bare_end=encode(SYS+'Thinking effort level: 0'+END)
        support=[]
        for q in SUPPORT:
            answers={rule(desk,*defaults,parse(q)) for defaults in DEFAULTS}
            assert len(answers)==1
            text=example(q)
            assert text.startswith('Plan this change.') or re.match(r'^CI-\d+\.',text), text
            support.append({'text':text,'ids':encode(text+' '+render(answers.pop())+'\n')})
        fixed=start+sum((b['ids'] for b in support[:4]),[])+end
        head=encode(SYS+short+END)
        long=encode(SYS+handbook+END)+fixed
        assert 1500<len(encode(handbook))<2200
        maximum=len(head)+len(start)+len(end)+sum(sorted((len(y['ids']) for y in support),reverse=True)[:4])
        assert maximum<=400, maximum
        arms.append(dict(name=desk,full=long,short=head,bare=head+bare_end,
                         fixed=head+fixed,demo=support,start=start,finish=end,cap=maximum))
    rows=json.loads(requests.read_bytes())
    assert [r['id'] for r in rows]==[f'n{i:02}{j}' for i in range(1,33) for j in 'ab']
    assert len({q['text'] for q in rows})==64
    cases=[]
    for i,item in enumerate(rows):
        assert set(item)=={'id','text'}
        msg=item['text']
        assert '<|' not in msg and 5<=len(msg)<700
        ids=encode(USER+msg+END+MODEL)
        assert tok.decode(ids,skip_special_tokens=False)==USER+msg+END+MODEL
        cases.append(dict(**item,h=(i//2)%4,ids=ids))
    return dict(arms=arms,cases=cases,grammar=base['grammar'],recall=base['recall'],
                chats=base['chats'],defaults=DEFAULTS)


if __name__=='__main__':
    data=encode(Path(sys.argv[1]),Path(sys.argv[2]))
    raw=json.dumps(data,separators=(',',':'),ensure_ascii=False,sort_keys=True).encode()
    with Path(sys.argv[3]).open('xb') as f:f.write(raw)
    print(sha256(raw).hexdigest(),len(raw))
    print([(a['name'],*[len(a[k]) for k in ('full','short','fixed','bare')],a['cap']) for a in data['arms']])
