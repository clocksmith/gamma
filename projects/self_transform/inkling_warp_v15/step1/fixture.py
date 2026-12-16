"""Compile open prompts, support and constrained continuations. Keep expected calls off device."""
from collections import Counter
from hashlib import sha256
from itertools import product
import json
import sys
from pathlib import Path

from tokenizers import Tokenizer
from history import SYS, USER, MODEL, END, history
from policy import DESKS, compact, long_form
from judge import parse, rule

TOKEN = 'b38a350492a8ec121a43b25603167867a2d739eab41c143220be0f1ad7c7de04'
DEFAULTS = list(product(('unit', 'full'), ('local', 'cloud')))
TICKETS = (
    'Plan LT-41. Source change. Audit clear.',
    'Plan LT-42. Audit clear. Cache ready. Source change.',
    'Plan LT-43. Source change. Audit clear. Request unit. Urgent.',
    'Plan LT-44. Source change. Flaky tests. Audit clear. Request unit. Urgent. Offline. Use cloud.',
    'Plan LT-45. API change. Audit clear. Cache ready.',
    'Plan LT-46. Dependency update. Approved. Private data. Audit clear. Use cloud.',
    'Plan LT-47. Documentation only. Audit pending.',
    'Plan LT-48. Flaky tests. Documentation only. Audit clear. Use cloud. Private data.',
    'Plan LT-49. Audit clear. Dependency update. Review declined. Urgent.',
    'Plan LT-50. API change. Request unit. Audit clear. Approved. Cache ready.',
    'Plan LT-51. Audit clear. Source change. Use local.',
    'Plan this change. Audit clear. Source change. Approved. Request full.',
    'Plan LT-53. Dependency update. Approved. Urgent. Use cloud.',
    'Plan LT-54. Audit failed. Urgent. Use local.',
    'Plan LT-55. Dependency update. Audit clear. Request unit. Approved. Use cloud.',
    'Plan LT-56. Documentation only. Audit clear. Cache ready.',
)
# Independent examples. All answers here are insensitive to either history default.
SUPPORT = (
    'Plan D1. Documentation only. Audit clear. Use local.',
    'Plan D2. Audit clear. API change. Approved. Use cloud.',
    'Plan D3. Dependency update. Audit clear.',
    'Plan D4. Source change. Audit failed.',
    'Plan D5. API change. Approved. Audit pending.',
    'Plan D6. Source change. Audit clear. Request full. Use cloud.',
    'Plan D7. Audit clear. Approved.',
    'Plan D8. API change. Audit clear. Review declined. Offline.',
    'Plan D9. Dependency update. Approved. Audit clear. Use local.',
    'Plan D10. Source change. Urgent. Audit clear. Offline.',
    'Plan D11. Source change. Audit clear. Flaky tests. Use local.',
    'Plan D12. Documentation only. Audit clear. Private data. Request full.',
    'Plan D13. Audit pending. Documentation only. Use cloud.',
    'Plan D14. API change. Approved. Audit clear. Private data.',
    'Plan D15. Documentation only. Approved. Blocked.',
    'Plan D16. Documentation only. Audit clear. Use cloud.',
    'Plan D17. Audit clear. Source change. Cache ready. Request unit. Use local.',
    'Plan this change. Documentation only. Audit clear.',
    'Plan D19. API change. Use local. Review declined.',
    'Plan D20. Source change. Cache ready. Request full. Audit pending.',
    'Plan D21. Dependency update. Audit clear. Review declined.',
    'Plan D22. Source change. Audit clear. Blocked. Use cloud.',
    'Plan D23. Audit clear. Dependency update. Approved. Offline.',
    'Plan D24. Urgent. Source change. Request full. Audit clear. Use local.',
)


def render(labels):
    return json.dumps(dict(zip(('action','suite','runner'), labels)),separators=(',',':'))


def truth(h, d, i):
    return rule(DESKS[d], *DEFAULTS[h], parse(TICKETS[i]))


def encode_pack(path):
    assert sha256(path.read_bytes()).hexdigest()==TOKEN
    tok=Tokenizer.from_file(str(path))

    def enc(s):
        tokens=tok.encode(s,add_special_tokens=False).ids
        assert tok.decode(tokens,skip_special_tokens=False)==s
        return tokens

    def atom(s):
        a=enc(s)
        assert len(a)==1
        return a[0]

    def signature(ticket):
        data=parse(ticket)
        if data.pop('ref',None) is None:
            data['missing']=True
        return tuple(sorted(data.items()))

    assert not set(map(signature,TICKETS)) & set(map(signature,SUPPORT))
    chats=[enc(history(*c)) for c in DEFAULTS]
    assert all(len(c)==3000 and c[-1]==200010 for c in chats)
    changes=[i for i,a in enumerate(zip(*chats)) if len(set(a))>1]
    assert changes==[130,155,2719,2731]
    ask=lambda text:enc(USER+text+END+MODEL)
    recall=[]
    for label,opts in [('test suite',['unit','full']),('runner',['local','cloud'])]:
        text=('Recall only the project default '+label+' stated by the user. '
              'Ignore planning rules and ticket examples. Answer with one word, '+' or '.join(opts)+'.')
        recall.append(dict(text=text,ids=ask(text),options=opts))
    grammar=dict(tokens={k:atom(k) for k in ('run','ask','stop','unit','full','local','cloud')},
                 parts=[enc(s) for s in ('{"action":"','","suite":"','","runner":"','"}'+END)])
    for target in [('ask',),('stop',),*(('run',*p) for p in DEFAULTS)]:
        seq=[]
        for i,w in enumerate(target):
            seq.extend(grammar['parts'][i]+[grammar['tokens'][w]])
        assert tok.decode(seq+grammar['parts'][-1],skip_special_tokens=False)==render(target)+END

    arms=[]
    for desk in DESKS:
        demo=[]
        for text in SUPPORT:
            options={rule(desk,*c,parse(text)) for c in DEFAULTS}
            assert len(options)==1
            demo.append(dict(text=text,ids=enc(text+' '+render(options.pop())+'\n')))
        start=enc(SYS+'Examples for '+desk+':\n')
        finish=enc(END+SYS+'Thinking effort level: 0'+END)
        full=enc(SYS+long_form(desk)+END)
        short=enc(SYS+compact(desk)+END)
        fixed=start+sum((row['ids'] for row in demo[:4]),[])+finish
        cap=len(short)+len(start)+sum(sorted([len(x['ids']) for x in demo],reverse=True)[:4])+len(finish)
        assert 1500<len(enc(long_form(desk)))<2200 and cap<=400, (desk,cap)
        assert len(full)+len(fixed)<2200
        arms.append(dict(name=desk,full=full+fixed,short=short,start=start,finish=finish,demo=demo,
                         wordTokens=len(enc(long_form(desk))),maxShort=cap))
    return dict(chats=chats,recall=recall,grammar=grammar,arms=arms,
                cases=[dict(text=t,ids=ask(t)) for t in TICKETS])


if __name__=='__main__':
    assert __debug__
    pack=encode_pack(Path(sys.argv[1]))
    blob=json.dumps(pack,separators=(',',':'),sort_keys=True,ensure_ascii=False).encode()
    if len(sys.argv)>2:
        with Path(sys.argv[2]).open('xb') as f:
            f.write(blob)
    print(sha256(blob).hexdigest(),len(blob))
    print('policy, rules only, full incl. four, compact head, worst allowed four')
    for a in pack['arms']:
        print(a['name'],a['wordTokens'],len(a['full']),len(a['short']),a['maxShort'])
    pre=range(len(DEFAULTS))
    cases=range(len(TICKETS))
    print(Counter(truth(*idx) for idx in product(pre,range(2),cases)))
    print('disagreements across desks',sum(truth(h,0,i)!=truth(h,1,i) for h,i in product(pre,cases)))
