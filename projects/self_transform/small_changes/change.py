"""PLAN.md's one arm: stock Inkling gets each request alone, with a thought. usage: change.py OUT QUESTIONS.jsonl [--count]

It is ../weak_spots/weak.py with other limits, and runs in the same folder of files. QUESTIONS comes from template.py. No test, true change or mark enters this process.
"""
import argparse
from pathlib import Path

import generate
import quick
import worker

READ, THOUGHT, ANSWER = 2100, 1500, 500  # the most tokens of a prompt, a thought and an answer
worker.WINDOW, worker.ANSWER, generate.LANES = READ + THOUGHT + ANSWER + 7, ANSWER, 12  # quick.prompt refuses a longer prompt, so every thought has its whole room
worker.ARMS = dict(think=(False, False, THOUGHT))  # no solved example, and the answer isn't opened


def prompt(tok, row, arm):
    return quick.prompt(tok, dict(id=row['id'], messages=[dict(role='user', content=row['spec'])]), worker.LEVEL, worker.WINDOW, ANSWER + THOUGHT)


worker.prompt = prompt
if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('output', type=Path)
    p.add_argument('questions', type=Path)
    p.add_argument('--count', action='store_true', help='print the prompt sizes and stop before the model loads')
    worker.execute(p.parse_args())
