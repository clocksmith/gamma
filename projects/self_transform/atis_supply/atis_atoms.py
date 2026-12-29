"""ATIS structural check. Inputs TRAIN.json DEV.json DB.sqlite. Totals only.
Pass --train-check TRAIN.json DB.sqlite to split train into disjoint groups.
The same original group ID must identify each template across split files.
"""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import re
import sqlite3

OPS = {'=':'=', '==':'=', '!=':'!=', '<>':'!=', '<':'<','>':'>','<=':'<=','>=':'>='}
WORDS = set('DISTINCT OR NOT IN EXISTS LIKE BETWEEN IS GROUP HAVING ORDER DESC LIMIT UNION INTERSECT EXCEPT'.split())
LEX = re.compile(r"""--[^\n]*|/\*.*?\*/|"(?:[^"]|"")*"|'(?:[^']|'')*'|`[^`]*`|\[[^\]]*\]|[\w$]+|!=|<>|==|<=|>=|[()=<>]""", re.S)

def syntax(q):
    atoms = set()
    stack = [False]
    for match in LEX.finditer(q):
        tok = match[0].upper()
        if tok == '(':
            stack.append(False)
        elif tok == ')':
            stack.pop()
        elif tok == 'SELECT':
            stack[-1] = True
            depth = sum(stack) - 1
            if depth > 0:
                atoms.add(('nested', depth))
        elif tok in WORDS:
            atoms.add(('word', tok))
        elif tok in OPS:
            atoms.add(('op', OPS[tok]))
    return atoms

def render(q, values):
    # One pass, whole variable names, so prefix collisions cannot cascade.
    # The corpus uses double quotes on strings, bare values on numerics.
    def replace(m):
        text = m[0]
        if text[:1] in ('"', "'"):
            k = text[1:-1]
            if k in values:
                return "'" + str(values[k]).replace("'", "''") + "'"
            return text
        return str(values.get(text, text))
    return LEX.sub(replace, q)

def inspector(db):
    con = sqlite3.connect(db.resolve().as_uri()+'?mode=ro&immutable=1', uri=True, cached_statements=0)
    con.execute('pragma query_only=ON')
    con.execute('pragma trusted_schema=OFF')
    atoms = set()
    def auth(action, a, b, database, source):
        if action == sqlite3.SQLITE_READ:
            if b:
                atoms.add(('column', a.lower(), b.lower()))
        elif action == sqlite3.SQLITE_FUNCTION:
            if b.lower() in ('load_extension','writefile','readfile'):
                return sqlite3.SQLITE_DENY
            atoms.add(('function', b.lower()))
        elif action != sqlite3.SQLITE_SELECT:
            return sqlite3.SQLITE_DENY
        return sqlite3.SQLITE_OK
    con.set_authorizer(auth)
    ticks = 0
    def interrupt():
        nonlocal ticks
        ticks += 1
        return ticks > 3000
    con.set_progress_handler(interrupt, 10000)
    cache = {}
    def execute(q):
        nonlocal ticks
        if q in cache:
            return cache[q]
        ticks = 0
        atoms.clear()
        try:
            cursor = con.execute(q)
            empty = True
            for _ in cursor:
                empty = False
            out = (frozenset(atoms | syntax(q)), empty)
        except sqlite3.Error as exc:
            if 'interrupt' in str(exc).lower():
                # Preparation has finished before execution of this size.
                # Treat its membership as unknown, never as a failed reference.
                out = (frozenset(atoms | syntax(q)), None)
            elif 'authorized' in str(exc).lower():
                raise RuntimeError("unexpected operation") from None
            else:
                out = None
        cache[q] = out
        return out
    return execute

def collect(rows, split, run):
    totals = Counter()
    cases, unknown = [], []
    groups = set()
    for r in rows:
        gid = r['group']
        groups.add(gid)
        defaults = {v['name']:v['example'] for v in r['variables']}
        for s in r['sentences']:
            if s['question-split'] != split:
                raise ValueError('unexpected split')
            vals = {**defaults, **s['variables']}
            variants = [run(render(q, vals)) for q in r['sql']]
            ok = [v for v in variants if v is not None and v[1] is not None]
            pending = [v[0] for v in variants if v is not None and v[1] is None]
            if pending:
                unknown.append((gid, frozenset(pending), frozenset(a for a,_ in ok)))
                totals['interrupted_questions'] += 1
                totals['interrupted_references'] += len(pending)
                totals['interrupted_without_success'] += not ok
            totals['questions'] += 1
            totals['reference_attempts'] += len(variants)
            totals['reference_errors'] += len(variants)-len(ok)-len(pending)
            if not ok:
                totals['no_success'] += 1
                continue
            empty = all(e for _,e in ok)
            totals['all_empty'] += empty
            totals['mixed_empty'] += any(e for _,e in ok) and not empty
            totals['some_error'] += len(ok) != len(variants)
            totals['multiple_atom_sets'] += len({a for a,_ in ok})>1
            cases.append((gid, frozenset(a for a,_ in ok), empty, len(ok)!=len(variants)))
    totals['groups'] = len(groups)
    totals['runnable'] = len(cases)
    return cases, totals, unknown

def gate(train, dev):
    ref = set()
    votes = defaultdict(set)
    seen = set()
    for g, alternatives, _, _ in train:
        seen.add(g)
        for atoms in alternatives:
            ref.add(atoms)
            for a in atoms:
                votes[a].add(g)
    familiar = {a for a,v in votes.items() if len(v)>=2}
    memo = {}
    def flags(a):
        if a not in memo:
            memo[a] = (bool(a) and a <= familiar, a in ref, any(a < r for r in ref))
        return memo[a]
    counts = Counter()
    counts.update({name:0 for name in ['containment','equality','any_strict_subset','equality_only','containment_empty','containment_incomplete']})
    pools = defaultdict(set)
    patterns = set()
    for g, alts, empty, incomplete in dev:
        f = [flags(a) for a in alts]
        reusable = all(p for p,_,_ in f)
        equal = any(e for _,e,_ in f)
        strict = any(s for _,_,s in f)
        primary = reusable and not (equal or strict)
        conditions = dict(shared_runnable_group=g in seen, familiar=reusable, any_exact=equal,
                          any_strict_subset=strict, strict_no_exact=strict and not equal,
                          equality=reusable and not equal, equality_only=reusable and not equal and strict,
                          containment=primary, containment_empty=primary and empty,
                          containment_incomplete=primary and incomplete,
                          containment_shared_group=primary and g in seen,
                          containment_some_reference=any(p and not e and not s for p,e,s in f))
        if primary:
            patterns.add(alts)
        for key, yes in conditions.items():
            counts[key] += int(yes)
            if yes:
                pools[key].add(g)
    counts['distinct_dev_sets'] = len(memo)
    counts['distinct_strict_subset_sets'] = sum(v[2] for v in memo.values())
    counts['distinct_train_sets'] = len(ref)
    counts['distinct_atoms_train'] = len(votes)
    counts['recurring_atoms_train'] = len(familiar)
    counts['g'] = (len(dev)+19)//20
    counts['N'] = len(dev)
    counts['containment_distinct_alt_families'] = len(patterns)
    return dict(questions=counts, groups={k:len(v) for k,v in pools.items()})

def bounds(train, dev, u_train, u_dev):
    # Lower bound: require support in completed train refs and no conflict
    # with even possible train refs. Upper bound: allow all possible support
    # and reject only conflicts with known train refs.
    def index(items):
        sets = set()
        votes = defaultdict(set)
        for g,alts,*_ in items:
            for a in alts:
                sets.add(a)
                for k in a:
                    votes[k].add(g)
        return sets,{k for k,v in votes.items() if len(v)>=2}
    known, sure = index(train)
    possible, maybe = index(train+u_train)
    out = {}
    for containment in (True,False):
        def qualifies(a, lower):
            pool = possible if lower else known
            return bool(a) and a <= (sure if lower else maybe) and a not in pool and (
                not containment or not any(a<r for r in pool))
        low = sum(all(qualifies(a,True) for a in alts) for g,alts,*_ in dev)
        high = sum(all(qualifies(a,False) for a in alts) for g,alts,*_ in dev)
        for g,pending,ok in u_dev:
            if ok:
                if all(qualifies(a,True) for a in ok) and not all(qualifies(a,True) for a in pending):
                    low -= 1
            elif any(qualifies(a,False) for a in pending):
                high += 1
        out['containment' if containment else 'equality'] = [low,high]
    nmax = len(dev)+sum(not ok for g,pending,ok in u_dev)
    out['N'] = [len(dev),nmax]
    out['g'] = [(len(dev)+19)//20,(nmax+19)//20]
    return out

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--train-check',action='store_true')
    p.add_argument('train',type=Path)
    p.add_argument('dev',type=Path,nargs='?')
    p.add_argument('db',type=Path)
    args=p.parse_args()
    x=json.loads(args.train.read_text())
    if args.train_check:
        if args.dev is not None:
            raise ValueError('extra file')
        ids={gid for i,gid in enumerate(sorted({r['group'] for r in x})) if i%10==0}
        y=[r for r in x if r['group'] in ids]
        x=[r for r in x if r['group'] not in ids]
    else:
        y=json.loads(args.dev.read_text())
    run=inspector(args.db)
    train,t,ut=collect(x,'train',run)
    dev,d,ud=collect(y,'train' if args.train_check else 'dev',run)
    print(json.dumps(dict(train=t, evaluation=d, completed_only=gate(train,dev),bounds=bounds(train,dev,ut,ud)), sort_keys=True))
if __name__=='__main__':
    main()
