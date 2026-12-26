"""Which 4-bit part costs right answers? The test's own fact and rule questions, asked again on Jupiter's processor with the parts switched one by one.

usage: which.py OUT TEXTS.jsonl REQUESTS.jsonl --dense FOLDER --experts FOLDER [--window N] [--answer N]      as for ../smaller.py, from its folder
It only looks for a cause. The questions are known by now, so nothing here is a blind result.
"""
import argparse
from pathlib import Path

import shared
import smaller


class Arms(dict):
    def __missing__(self, arm):  # the planted fault of smaller.py sits in the experts alone, which answer no question here
        return dict(experts=('experts',))[arm]


smaller.ARMS = Arms(stock=(), attention=('attention',), middle=('experts', 'head', 'words'), all=('experts', 'attention', 'head', 'words'))
shared.grouped = lambda rows, mark: (rows, {r['id']: 0 for r in rows})  # these questions share only the chat's first tokens

if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('output', type=Path)
    p.add_argument('texts', type=Path)
    p.add_argument('requests', type=Path)
    p.add_argument('--dense', type=Path, required=True)
    p.add_argument('--experts', type=Path, required=True)
    p.add_argument('--window', type=int, default=2048)
    p.add_argument('--answer', type=int, default=400)
    p.add_argument('--count', action='store_true')
    smaller.execute(p.parse_args())
