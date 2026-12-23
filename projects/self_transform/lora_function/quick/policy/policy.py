"""Row 14's questions, examples and marks for QUICK.md's round. The questions are the author's held-out ones.

usage: policy.py build DATA OUT          writes requests.jsonl, examples.jsonl and key.json
       policy.py mark KEY.json RUN EXACT OPEN   writes both sets of marks from RUN's three answer files
DATA is the author's published folder at the revision in PLAN.md. solve() works out each answer from the words of the question alone. The
author's key also follows four habits that the question does not state, so build leaves out every question whose answer depends on one.
"""
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import re
import sys

FILES = {'eval_ood.jsonl': 'f77cc32080ffb340837d6cde75a9b10fb2fda6942d5b51273ca5a21795bc324a',
         'counterfactual.jsonl': '37719dce789b355f334133edf006ae71a660f26ea502554d595af5d6f0573479',
         'train.jsonl': 'bd7d354c3e26f64ae1fb01d5218d1d7f1973beac09d7c3b7c3a8c74235d0c9a5',
         'sft_train_r2.jsonl': '9626620df95d8eec10bcdbb6431ecf47af0dd1a9c63535af68abd3c47110b2b7'}
EACH, ARMS = 16, ('stock', 'strong', 'lora')
RANK = {'approve': 0, 'escalate': 1, 'deny': 2}
LINE = re.compile(r'<answer>(.*)</answer>')


def value(words):
    return {'True': True, 'False': False}.get(words, int(words) if re.fullmatch(r'-?\d+', words) else words)


def fires(words, facts, whole_rule):
    """(True, False or None when it cannot be checked, the facts it reads, the ones that are missing).

    With `whole_rule`, a joined rule cannot be checked once any of its facts is missing. Without it, "x or y" fires when x does and
    "x and y" fails when x does, whatever y is.
    """
    for joint, settles in ((' and ', False), (' or ', True)):
        if joint in words:
            parts = [fires(w, facts, whole_rule) for w in words.split(joint)]
            read, missing = ([f for p in parts for f in p[n]] for n in (1, 2))
            if not whole_rule and any(p[0] is settles for p in parts):
                return settles, read, []
            settled = settles if any(p[0] is settles for p in parts) else not settles
            return None if missing else settled, read, missing
    name, test, right = re.fullmatch(r'(\w+) is (at least |one of |before |)(.+)', words).groups()
    if name not in facts:
        return None, [name], [name]
    left = facts[name]
    if test == 'at least ':
        return left >= value(right), [name], []
    if test == 'one of ':
        return left in right.split(', '), [name], []
    return left < right if test == 'before ' else left == value(right), [name], []


def solve(question, severe_only=True, whole_rule=True, quiet=True, earliest=True):
    """The answer that the question's rules give. ISO dates compare as text. The defaults are the author's four habits.

    `severe_only`: a rule that cannot be checked counts only if it would deny or escalate. `whole_rule`: see fires. `quiet`: missing facts
    are named only when they turn an approve. `earliest`: of the rules that cannot be checked, the answer names the first, not the most severe.
    """
    head, rest = question.split('\nRequest facts:\n')
    facts = {k: value(v) for k, v in (x[2:].split(': ', 1) for x in rest.split('\n\n')[0].splitlines())}
    lines = head.splitlines()[1:]
    default = re.fullmatch(r'Default: if no rule fires, (\w+)\.', lines[-1])[1]
    best, unknown = None, []
    for line in lines[:-1]:
        rule, words, then = re.fullmatch(r'(R\d+)\. If (.+), then (\w+)\.', line).groups()
        fired, read, missing = fires(words, facts, whole_rule)
        unknown += [(rule, m, RANK[then]) for m in missing if not severe_only or then != 'approve']
        if fired and (best is None or RANK[then] > RANK[best[0]]):
            best = then, rule, sorted(set(read))
    decision, rule, read = best or (default, 'default', [])
    names = sorted({m for _, m, _ in unknown})
    if decision == 'approve' and unknown:
        return dict(decision='escalate', rule=(unknown[0] if earliest else max(unknown, key=lambda u: u[2]))[0], facts=[], missing=names)
    return dict(decision=decision, rule=rule, facts=read, missing=[] if quiet else names)


def plain(row):
    """Every way to read the question gives the author's answer."""
    return all(solve(row['messages'][-1]['content'], *habits) == row['answer'] for habits in product((True, False), repeat=4))


def mark(reply, want):
    """(the whole answer is right, it is right where the question is open, the decision alone is right).

    The reply must end with its only answer line, as the question asks. The question is open where a missing fact turns an approve: it does
    not say whether the deciding rule is then the unchecked one or the approve, nor which facts that rule read. The second mark asks there
    for the decision and the missing facts only. Everywhere else it is the first.
    """
    lines = reply.strip().splitlines()
    found = LINE.fullmatch(lines[-1].strip()) if lines and len(LINE.findall(reply)) == 1 else None
    try:
        said = json.loads(found[1]) if found else None
    except ValueError:
        said = None
    same = [type(said) is dict and said.get(k) == want[k] for k in ('decision', 'missing')]
    return said == want, all(same) if want['missing'] else said == want, same[0]


def rows(path):
    return [json.loads(x) for x in path.read_text().splitlines()]


def build(data, out):
    for name, digest in FILES.items():
        if sha256((data/name).read_bytes()).hexdigest() != digest:
            raise ValueError(name + ' is not the pinned file')
    other, flips, train = (rows(data/name) for name in ('eval_ood.jsonl', 'counterfactual.jsonl', 'train.jsonl'))
    for r in other + flips + train:
        if solve(r['messages'][-1]['content']) != r['answer']:
            raise ValueError('we cannot explain the key of ' + r['id'])
    unclear = {r['id'].rstrip('t') for r in flips if not plain(r)}
    asked = [r for r in other if plain(r)][:EACH] + [r for r in flips if r['id'].rstrip('t') not in unclear][:EACH]
    train = [r for r in train if plain(r)]
    taught = {r['id']: r['messages'] for r in rows(data/'sft_train_r2.jsonl')}
    # The first training case that is denied, the first approved, and the first escalated because a fact is missing.
    kinds = (lambda a: a['decision'] == 'deny', lambda a: a['decision'] == 'approve', lambda a: a['decision'] == 'escalate' and a['missing'])
    shown = [taught[next(r['id'] for r in train if kind(r['answer']))] for kind in kinds]
    out.mkdir(mode=0o700)
    lines = {'requests.jsonl': [dict(id=r['id'], messages=[dict(role=m['role'], content=m['content']) for m in r['messages']]) for r in asked],
             'examples.jsonl': [dict(question=m[-2]['content'], thought=m[-1]['reasoning_content'], answer=m[-1]['content']) for m in shown]}
    for name, items in lines.items():
        (out/name).write_text(''.join(json.dumps(x, sort_keys=True) + '\n' for x in items))
    (out/'key.json').write_text(json.dumps({r['id']: r['answer'] for r in asked}, indent=1, sort_keys=True) + '\n')


def marks(key, run):
    out = {}
    for arm in ARMS:
        said = {r['id']: r['answer'] for r in rows(run/arm/'answers.jsonl')}
        if set(said) != set(key):
            raise ValueError(arm + ' did not answer the 32 questions')
        found = {i: mark(said[i], key[i]) for i in key}
        for n, name in enumerate(('exact', 'open', 'decision')):
            out.setdefault(name, {})[arm] = {i: m[n] for i, m in found.items()}
    return out


if __name__ == '__main__':
    if sys.argv[1] == 'build':
        build(Path(sys.argv[2]), Path(sys.argv[3]))
    else:
        found = marks(json.loads(Path(sys.argv[2]).read_text()), Path(sys.argv[3]))
        for name, path in zip(('exact', 'open'), sys.argv[4:6], strict=True):
            Path(path).write_text(json.dumps(found[name], indent=1, sort_keys=True) + '\n')
        print('decision alone right:', {a: sum(d.values()) for a, d in found['decision'].items()})
