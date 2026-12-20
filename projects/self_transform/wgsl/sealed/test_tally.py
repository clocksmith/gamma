import tally as t

rows = [dict(id=i, ended=i != 'c', think=dict(started=i == 'b', closed=False, tokens=3), answer_tokens=5, wall_ns=10**9) for i in 'abcd']
grades = {i: dict(solved=i in 'ab', compiled=i != 'd') for i in 'abcd'}
x = t.tally(rows, grades, dict(a='logic', b='syntax', c='logic', d='both'))
assert x['solved'] == 2 and x['compiled'] == 3 and x['missed_after_a_cut'] == 1 and x['thinking_tokens'] == 12 and x['seconds'] == 4
assert x['solved_by_fault'] == {'logic': '1 of 2', 'syntax': '1 of 1', 'both': '0 of 1'}


def rule(d, n):
    return t.decide({'direct/a': dict(solved=d), 'direct/b': dict(solved=1), 'think/a': dict(solved=n)})['room']


assert rule(20, 28) and not rule(21, 28) and not rule(33, 48) and rule(32, 40)
print('tally ok')
