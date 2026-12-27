"""SCREEN.md's programs around Inkling. They load no model.

usage: screen.py prepare PARTS.json OUT           what the free rivals say about the 32, and what Inkling is asked     (needs scikit-learn 1.6.1)
       screen.py practice OUT                     the same questions on made-up messages, without a rival               (needs scikit-learn 1.6.1)
       screen.py find OUT ARM RUN                 the intents in Inkling's answers. ARM is once or thought
       screen.py reduced PARTS.json OUT RUN RUN   the classifier on Inkling's states, from the first two slices alone   (needs numpy)
       screen.py full PARTS.json OUT RUN...       the same from the runs over all slices, the first two among them      (needs numpy)
       screen.py mark PARTS.json OUT NAME...      right answers of OUT/NAME.json. Runs last, after the hashes are pushed

PARTS is count.py's private file, and OUT stays private too. Only `mark` compares anything with the labels of the 32. The commands print hashes and
counts, and no message, number or label of the 32.
"""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

import count

PARTS = '4c595a910106c6b825c6bb6d4d55b06e0eb7f42fb2a646f9a5ba1a483eafa533'
FREE, BAR, SLICE = ('nearest', 'five', 'svm'), 30, 1000
SETTINGS = {'once': dict(arm='once', level='0.2', opened=True, thought_cap=0, window=3072, answer_cap=8, lanes=12),
            'thought': dict(arm='thought', level='0.2', opened=False, thought_cap=600, window=3072, answer_cap=8, lanes=12)}
PENALTIES = 10, 1, .1, .01  # times the mean squared length of a centred state
FITS = dict(reduced=(2, 400), full=(None, 1000))  # how many slices each fit takes, and how many of its last fitting messages choose the penalty
HERE = Path(__file__).resolve().parent


def need(true, why):
    if not true:
        raise SystemExit(why)


def digest(path):
    return sha256(Path(path).read_bytes()).hexdigest()


def save(path, value):
    with Path(path).open('x') as f:
        f.write(json.dumps(value) + '\n' if not isinstance(value, list) else ''.join(json.dumps(x) + '\n' for x in value))
    print(Path(path).name, digest(path))


def lines(path):
    return [json.loads(x) for x in Path(path).read_text().splitlines()]


def parts(path):
    need(digest(path) == PARTS, 'not the split of the count')
    return json.loads(Path(path).read_text())


def nearest(fitting, asked):
    """For each asked message the places of its five nearest in `fitting`, the nearest first. The same cosine and ties as count.rivals."""
    import numpy
    from scipy.sparse import hstack
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.preprocessing import normalize
    texts, labels, new = [x['text'] for x in fitting], [x['label'] for x in fitting], [x['text'] for x in asked]
    views = [TfidfVectorizer(analyzer='word', ngram_range=(1, 2), token_pattern=r'(?u)\b\w+\b'), TfidfVectorizer(analyzer='char', ngram_range=(3, 5))]
    known = normalize(hstack([v.fit_transform(texts) for v in views]).tocsr())
    fresh = normalize(hstack([v.transform(new) for v in views]).tocsr())
    names = sorted(set(labels))
    place = numpy.array([names.index(x) for x in labels])
    return [[int(i) for i in numpy.lexsort((numpy.arange(len(labels)), place, -row))[:count.NEAR]] for row in numpy.round((fresh @ known.T).toarray(), 12)]


def ask(fitting, asked):
    """The questions for Inkling, by place among the asked. No label of an asked message enters."""
    names = sorted({x['label'] for x in fitting})
    flat = lambda text: ' '.join(text.split())
    frame, out = (HERE/'prompt.txt').read_text().strip(), []
    listed = '\n'.join(f'{n} {name}' for n, name in enumerate(names, 1))
    for n, near in enumerate(nearest(fitting, asked)):
        solved = '\n\n'.join(f"Message: {flat(fitting[i]['text'])}\nIntent: {names.index(fitting[i]['label']) + 1}" for i in reversed(near))
        put = dict(intents=listed, solved=solved, message=flat(asked[n]['text']))
        out.append(dict(id=f'item-{n}', text=re.sub(r'\{(intents|solved|message)\}', lambda m: put[m[1]], frame)))  # in one pass, so a brace in a message stays
    return out


def prepare(fitting, asked, out, rivals=True):
    out = Path(out)
    out.mkdir()
    save(out/'questions.jsonl', ask(fitting, asked))
    states = [dict(id=f'item-{n}', text=x['text']) for n, x in enumerate(asked)] + [dict(id=f'fit-{n}', text=x['text']) for n, x in enumerate(fitting)]
    for n in range(0, len(states), SLICE):
        save(out/f'states-{n // SLICE}.jsonl', states[n:n + SLICE])
    if rivals:
        for name, said in count.rivals(fitting, asked)[0].items():
            save(out/f'{name}.json', said)


def number(row, most):
    """The number in an answer, or in words why it can't be used."""
    if not row['ended']:
        return 'unfinished'
    found = re.fullmatch(r'[0-9]{1,3}', row['answer'].strip())
    if not found:
        return 'not a number alone'
    return int(found[0]) if 1 <= int(found[0]) <= most else 'a number outside the list'


def find(out, arm, run):
    out, run = Path(out), Path(run)
    names = re.findall(r'^\d+ (.+)$', lines(out/'questions.jsonl')[0]['text'].split('\n\n')[1], re.M)
    receipt, rows = json.loads((run/'receipt.json').read_text()), lines(run/'answers.jsonl')
    need(all(receipt.get(k) == v for k, v in SETTINGS[arm].items()), 'a run with other settings')
    need(receipt['data'] == digest(out/'questions.jsonl') and receipt['answers'] == digest(run/'answers.jsonl'), 'a run on other questions, or changed answers')
    by = {r['id']: r for r in rows}
    ids = [r['id'] for r in lines(out/'questions.jsonl')]
    need(len(rows) == len(ids) and set(by) == set(ids), 'an answer is missing or doubled')
    need(arm == 'thought' or not any(r['think']['started'] for r in rows), 'a thought in the arm without one')
    said = [number(by[i], len(names)) for i in ids]
    print(json.dumps(dict(answers=len(rows), usable=sum(type(x) is int for x in said), fell_out=Counter(x for x in said if type(x) is str),
                          thoughts=sum(r['think']['started'] for r in rows), cut_thoughts=sum(r['think']['started'] and not r['think']['closed'] for r in rows),
                          thought_tokens=sum(r['think']['tokens'] for r in rows), steps=receipt['steps'], read_once=receipt['read_once'], read_alone=receipt['read_alone'])))
    save(out/f'{arm}.json', [names[x - 1] if type(x) is int else '' for x in said])


def ridge(known, labels, asked, inner):
    """Labels for `asked` from a linear map onto one column for each label. The penalty comes from the last `inner` of `known`, then all of them are fitted."""
    import numpy as np
    names = sorted(set(labels))
    want = np.array([names.index(x) for x in labels])

    def said(x, y, new, penalty):
        unit = lambda z: z/np.linalg.norm(z, axis=1, keepdims=True)
        x, new = unit(x.astype(np.float64)), unit(new.astype(np.float64))
        middle = x.mean(0)
        x, goal = x - middle, np.eye(len(names))[y]
        share = goal.mean(0)
        size = penalty*(x**2).sum(1).mean()
        with np.errstate(all='ignore'):  # numpy 2.0 on a Mac warns about sound products. What counts is checked below
            w = np.linalg.solve(x.T @ x + size*np.eye(x.shape[1]), x.T @ (goal - share))
            score = (new - middle) @ w + share
        need(np.isfinite(score).all(), 'a fit that is not finite')
        return score.argmax(1)  # an exact tie goes to label order
    cut = len(known) - inner
    need(cut > 0, 'too few messages to choose a penalty')
    right = [int((said(known[:cut], want[:cut], known[cut:], p) == want[cut:]).sum()) for p in PENALTIES]
    best = PENALTIES[right.index(max(right))]  # a tie goes to the larger penalty
    return [names[i] for i in said(known, want, asked, best)], dict(fitted_on=len(known), labels_among_them=len(names), penalties=PENALTIES, right_of_the_inner_part=right, chosen=best)


def fit(fitting, asked, out, runs, size):
    import numpy as np
    out, seen, (first, inner) = Path(out), {}, FITS[size]
    files = [out/f'states-{n}.jsonl' for n in range(-(-(len(asked) + len(fitting))//SLICE))][:first]
    by = {json.loads((Path(r)/'receipt.json').read_text())['data']: Path(r) for r in runs}
    need(len(by) == len(runs) == len(files) and set(by) == {digest(f) for f in files}, 'one run for each slice')
    spent = [0, 0]
    for f in files:
        run = by[digest(f)]
        receipt, states = json.loads((run/'receipt.json').read_text()), np.load(run/'states.npy')
        ids = [r['id'] for r in lines(f)]
        need(receipt['arm'] == 'states' and receipt['states'] == digest(run/'states.npy') and len(states) == len(ids) and np.isfinite(states).all(), 'a slice that is changed or not whole')
        seen.update(zip(ids, states))
        spent = [spent[0] + receipt['read_alone'], spent[1] + receipt['read_ns']]
    pick = lambda word, n: np.stack([seen[f'{word}-{i}'] for i in range(n)])
    known = len(seen) - len(asked)  # the slices hold the asked messages first, then the fitting ones in order
    said, how = ridge(pick('fit', known), [x['label'] for x in fitting[:known]], pick('item', len(asked)), inner)
    print(json.dumps(dict(how, read_alone=spent[0], read_seconds=round(spent[1]/1e9))))
    save(out/f'{size}.json', said)


def mark(asked, out, names):
    truth, right = [x['label'] for x in asked], {}
    for name in dict.fromkeys((*FREE, *names)):
        said = lines(Path(out)/f'{name}.json')
        need(len(said) == len(truth), 'an answer is missing: ' + name)
        right[name] = [a == b for a, b in zip(said, truth)]
    only = lambda a, b: sum(x and not y for x, y in zip(right[a], right[b]))
    out = dict(messages=len(truth), right={n: sum(r) for n, r in right.items()})
    out['against_the_free_rivals'] = {n: {f: dict(repairs=only(n, f), regressions=only(f, n)) for f in FREE} for n in names if n not in FREE}
    out['next'] = 'stop' if max(out['right'].values()) >= BAR else 'go on'
    print(json.dumps(out, indent=1))


def main(command, *args):
    if command == 'practice':
        import made_up
        prepare(*made_up.parts(), args[0], rivals=False)
    elif command == 'find':
        need(args[1] in SETTINGS, 'ARM is once or thought')
        find(*args)
    else:
        split = parts(args[0])
        if command == 'prepare':
            prepare(split['fitting'], split['later'], args[1])
        elif command in FITS:
            fit(split['fitting'], split['later'], args[1], args[2:], command)
        else:
            mark(split['later'], args[1], args[2:])


if __name__ == '__main__':
    given = len(sys.argv) - 2
    need(len(sys.argv) > 1 and sys.argv[1] in ('prepare', 'practice', 'find', 'reduced', 'full', 'mark') and
         {'prepare': given == 2, 'practice': given == 1, 'find': given == 3, 'reduced': given == 4, 'full': given > 2, 'mark': given > 1}[sys.argv[1]], __doc__)
    main(*sys.argv[1:])
