"""SCREEN.md's one arm: stock Inkling reads each message at once, without a thought. usage: kit_read.py OUT QUESTIONS.jsonl [--count]

It is ../small_changes/change.py with one arm and smaller limits, and runs in the same folder of files. QUESTIONS comes from behind.py. No catalog, kit or
key enters this process.
"""
import argparse
from pathlib import Path

import generate
import quick
import worker

worker.WINDOW, worker.ANSWER, generate.LANES = 2048, 100, 12
worker.ARMS = dict(once=(False, True, 0))  # no solved case from the worker, the answer is opened so that it can't think, and no thought


def prompt(tok, row, arm):
    """One that leaves no room for a whole answer in the window is refused, and nothing is asked."""
    return quick.prompt(tok, dict(id=row['id'], messages=[dict(role='user', content=row['spec'])]), worker.LEVEL, worker.WINDOW, worker.ANSWER)


worker.prompt = prompt
if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('output', type=Path)
    p.add_argument('questions', type=Path)
    p.add_argument('--count', action='store_true', help='print the prompt sizes and stop before the model loads')
    worker.execute(p.parse_args())
