"""Asks stock Inkling PLAN.md's requests as they are, each with a thought. usage: weak.py OUT QUESTIONS.jsonl [--count]

It is ../wgsl/prompts/worker.py with other words and one arm. No check and no right reply enters this process.
"""
import argparse
from pathlib import Path

import generate
import quick
import worker

worker.WINDOW, worker.ANSWER, generate.LANES, THOUGHT = 5120, 1200, 12, 3000
worker.ARMS = dict(think=(False, False, THOUGHT))  # no solved example, the answer isn't opened, and the most tokens of a thought


def prompt(tok, row, arm):
    return quick.prompt(tok, dict(id=row['id'], messages=[dict(role='user', content=row['spec'])]), worker.LEVEL, worker.WINDOW, worker.ANSWER + THOUGHT)


worker.prompt = prompt
if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('output', type=Path)
    p.add_argument('questions', type=Path)
    p.add_argument('--count', action='store_true', help='print the prompt sizes and stop before the model loads')
    worker.execute(p.parse_args())
