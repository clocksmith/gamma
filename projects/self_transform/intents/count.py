"""COUNT.md's count of decided customer messages. It loads no model.

usage: count.py split TRAIN.csv TEST.csv WORK      checks both files' hashes and sorts the training messages into three parts.
                                                   WORK must be new, and it stays private
       count.py tokens WORK TOKENIZER.json         counts Inkling's tokens                         (needs tokenizers)
       count.py rivals WORK                        fits three ordinary classifiers and counts      (needs scikit-learn 1.6.1)
       count.py verdict WORK                       says which stops hold

Both CSV files have the columns text and category. A row's ID is its place after the header, from 0. Every command prints counts and label names only.
Of the test file it reads the texts, to drop equal ones from training and to count them. It never uses their labels and writes none of its texts.
"""
from collections import Counter, defaultdict
import csv
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

TAG = 'tri1-intent-v1'
COUNT, LATER, TEST = 320, 32, 128  # messages for this count, for a later screen, and the independent groups that the sealed test must hold
WINDOW, LEAD, NEAR = 8192, 30, 5
TOKENIZER = 'b38a350492a8ec121a43b25603167867a2d739eab41c143220be0f1ad7c7de04'
SOURCES = dict(train='b06e26ac675513959a63135f11b94ea7786ed02da65db93a5650d8838cbc664b', test='d12d6e3bc4c3103966ae786dc435913c0c563dfa328f5a3646d0e62cfeeb474d')
VERSIONS = {'numpy': '2.0.2', 'scipy': '1.13.1', 'sklearn': '1.6.1'}


def same(text):
    """Two texts with the same result are one group."""
    return re.sub(r'\d+', '<number>', ' '.join(text.lower().split()))


def table(path, columns):
    with open(path, encoding='utf-8', newline='') as f:
        rows = list(csv.DictReader(f, strict=True))
    if not rows or any(not (r.get(c) or '').strip() for r in rows for c in columns):
        raise SystemExit('a file needs the columns ' + ' and '.join(columns) + ', and no empty field in them')
    return [tuple(r[c] for c in columns) for r in rows]


def split(train, sealed):
    """The three parts, and what is counted on the way. `train` holds pairs of text and label, `sealed` texts."""
    closed, groups = {same(t) for t in sealed}, defaultdict(list)
    for i, (text, _) in enumerate(train):
        groups[same(text)].append(i)
    kept = [rows for key, rows in groups.items() if key not in closed]
    kept.sort(key=lambda rows: sha256((TAG + str(rows[0])).encode()).hexdigest())  # rows[0] is the smallest ID
    items = [dict(id=rows[0], text=train[rows[0]][0], label=train[rows[0]][1]) for rows in kept]
    parts = dict(count=items[:COUNT], later=items[COUNT:COUNT + LATER], fitting=items[COUNT + LATER:])
    names = sorted({label for _, label in train})
    supply = Counter(x['label'] for x in parts['fitting'])
    facts = dict(training_rows=len(train), training_groups=len(groups), groups_also_in_test=len(groups) - len(kept), test_rows=len(sealed), test_groups=len(closed),
                 parts={part: len(rows) for part, rows in parts.items()}, labels=len(names),
                 groups_with_conflicting_labels=sum(len({train[i][1] for i in rows}) > 1 for rows in kept),
                 ceiling_of_all_training_rows=ceiling(train),
                 fitting_supply={n: supply[n] for n in names})  # no other part by label: with the public totals, a second one would give away the later 32
    facts['supply_fails'] = [why for why, holds in (
        ('the sealed test holds fewer than %d groups' % TEST, len(closed) < TEST),
        ('too few training groups', not parts['fitting']),
        ('a label is missing from fitting', any(not supply[n] for n in names))) if holds]
    return parts, facts


def ceiling(pairs):
    """The most that any rule can get right which gives equal texts equal labels."""
    by = defaultdict(Counter)
    for text, label in pairs:
        by[text][label] += 1
    return sum(max(c.values()) for c in by.values())


def tokens(parts, size, whole):
    """`size` counts the tokens of a text, `whole` puts Inkling's marks around a request."""
    line = lambda x: x['text'] + ' => ' + x['label']
    items, one = [x for part in ('fitting', 'later', 'count') for x in parts[part]], {}
    for x in parts['fitting']:
        one.setdefault(x['label'], x)
    longest = max((x['text'] for x in parts['count']), key=size)
    examples = '\n'.join(map(line, items))
    return dict(label_names=size('\n'.join(sorted(one))), one_example_of_each_class=size('\n'.join(line(one[n]) for n in sorted(one))), all_examples=size(examples),
                longest_message=size(longest), all_examples_and_a_request=size(whole(examples + '\n' + longest)), window=WINDOW)


def vote(labels):
    """The plurality of the nearest labels, which come nearest first. Among tied ones the nearest wins."""
    votes = Counter(labels)
    return max(votes, key=lambda x: (votes[x], -labels.index(x)))


def rivals(fitting, asked):
    """Each rival's labels for `asked`, and the five nearest labels. Nothing of `asked` reaches a fit."""
    import warnings
    import numpy, scipy, sklearn
    from scipy.sparse import hstack
    from sklearn.exceptions import ConvergenceWarning
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.preprocessing import normalize
    from sklearn.svm import LinearSVC
    found = {m.__name__: m.__version__ for m in (numpy, scipy, sklearn)}
    if found != VERSIONS:
        raise SystemExit('other versions than the plan names: ' + json.dumps(found))
    texts, labels, new = [x['text'] for x in fitting], [x['label'] for x in fitting], [x['text'] for x in asked]
    views = [TfidfVectorizer(analyzer='word', ngram_range=(1, 2), token_pattern=r'(?u)\b\w+\b'), TfidfVectorizer(analyzer='char', ngram_range=(3, 5))]
    known = normalize(hstack([v.fit_transform(texts) for v in views]).tocsr())  # each view has length 1, so both weigh the same
    fresh = normalize(hstack([v.transform(new) for v in views]).tocsr())
    names = sorted(set(labels))
    place, near = numpy.array([names.index(x) for x in labels]), []
    for row in numpy.round((fresh @ known.T).toarray(), 12):
        near.append([labels[i] for i in numpy.lexsort((numpy.arange(len(labels)), place, -row))[:NEAR]])  # the nearest first, then by label
    with warnings.catch_warnings():
        warnings.simplefilter('error', ConvergenceWarning)
        machine = LinearSVC(C=1, loss='squared_hinge', penalty='l2', dual=True, tol=1e-6, max_iter=100000, random_state=0).fit(known, place)
    score = machine.decision_function(fresh)
    return dict(nearest=[x[0] for x in near], five=[vote(x) for x in near], svm=[names[i] for i in score.argmax(1)]), near


def marks(asked, said, near):
    truth = [x['label'] for x in asked]
    right = {name: [a == b for a, b in zip(answers, truth)] for name, answers in said.items()}
    pairs = [(a, b) for a in said for b in said if a != b]
    return dict(messages=len(truth), right={n: sum(r) for n, r in right.items()}, not_all_three_agree=sum(len(set(x)) > 1 for x in zip(*said.values())),
                all_three_wrong=sum(not any(x) for x in zip(*right.values())), right_where_the_other_is_wrong={f'{a}, not {b}': sum(x and not y for x, y in zip(right[a], right[b])) for a, b in pairs},
                right_label_among_the_five=sum(t in x for t, x in zip(truth, near)), ceiling=ceiling([(x['text'], x['label']) for x in asked]))


def verdict(facts, size, counts):
    best = max(counts['right'].values())
    stops = ['supply fails: ' + why for why in facts['supply_fails']]
    if size['all_examples_and_a_request'] <= WINDOW:
        stops.append('all examples and a request fit the window')
    if counts['ceiling'] - best < LEAD:
        stops.append('the ceiling leads the best rival by fewer than %d' % LEAD)
    return dict(ceiling=counts['ceiling'], best_rival=best, lead=counts['ceiling'] - best, stops=stops, next='stop' if stops else 'plan the screen with stock Inkling')


def main(command, *paths):
    paths = list(map(Path, paths))
    work = paths[2 if command == 'split' else 0]
    load = lambda name: json.loads((work/name).read_text())
    if command == 'split':
        found = {name: sha256(p.read_bytes()).hexdigest() for name, p in zip(('train', 'test'), paths)}
        if found != SOURCES:
            raise SystemExit('not the two files that the plan names')
        train, sealed = table(paths[0], ('text', 'category')), [t for t, in table(paths[1], ('text',))]
        parts, out = split(train, sealed)
        out['sha256'] = found
        work.mkdir()
        (work/'parts.json').write_text(json.dumps(parts))
        out['sha256']['parts'] = sha256((work/'parts.json').read_bytes()).hexdigest()
    elif command == 'tokens':
        from tokenizers import Tokenizer
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'small_changes'))
        from template import whole
        if sha256(paths[1].read_bytes()).hexdigest() != TOKENIZER:
            raise SystemExit("not Inkling's tokenizer")
        tok = Tokenizer.from_file(str(paths[1]))
        out = tokens(load('parts.json'), lambda text: len(tok.encode(text, add_special_tokens=False).ids), whole)
    elif command == 'rivals':
        parts = load('parts.json')
        said, near = rivals(parts['fitting'], parts['count'])
        out = marks(parts['count'], said, near)
    else:
        out = verdict(load('split.json'), load('tokens.json'), load('rivals.json'))
    with open(work/(command + '.json'), 'x') as f:  # a second run can't replace the first
        json.dump(out, f, indent=1)
    print(json.dumps(out, indent=1))


if __name__ == '__main__':
    if len(sys.argv) < 2 or len(sys.argv) - 2 != dict(split=3, tokens=2, rivals=1, verdict=1).get(sys.argv[1]):
        raise SystemExit(__doc__)
    main(*sys.argv[1:])
