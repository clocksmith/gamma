"""One of PLAN.md's two arms: stock Inkling gets each request alone, at once or with a thought. usage: change.py OUT QUESTIONS.jsonl once|think [--count]

It is ../weak_spots/weak.py with other limits and two arms, and runs in the same folder of files, with template.py beside it. QUESTIONS comes from
template.py. No test, true change or mark enters this process. The two arms run apart, because the second may not be needed.
"""
import argparse
from pathlib import Path

import generate
import quick
from template import ANSWER, REQUEST, THOUGHT
import worker

worker.WINDOW, worker.ANSWER, generate.LANES = REQUEST + THOUGHT + ANSWER + 7, ANSWER, 6  # 8,192, the reader's longest window, and six requests at a time
ARMS = dict(once=(False, True, 0), think=(False, False, THOUGHT))  # no solved example. `once` has its answer opened, so that it can't think


def prompt(tok, row, arm):
    """The same prompt in both arms. One over REQUEST is refused in both, so every thought has its whole room."""
    return quick.prompt(tok, dict(id=row['id'], messages=[dict(role='user', content=row['spec'])]), worker.LEVEL, worker.WINDOW, ANSWER + THOUGHT)


worker.prompt = prompt
if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('output', type=Path)
    p.add_argument('questions', type=Path)
    p.add_argument('arm', choices=ARMS)
    p.add_argument('--count', action='store_true', help='print the prompt sizes and stop before the model loads')
    args = p.parse_args()
    worker.ARMS = {args.arm: ARMS[args.arm]}
    worker.execute(args)
