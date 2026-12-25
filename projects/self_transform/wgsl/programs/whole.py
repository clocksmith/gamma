"""Asks stock Inkling for PLAN.md's whole shaders. usage: whole.py OUT QUESTIONS.jsonl [--count]

It is ../prompts/worker.py with other words, a wider window and one arm. No answer key enters this process.
"""
from pathlib import Path

import generate
import worker
import quick

NOTES = Path(__file__).with_name('notes.txt').read_text().strip()
ASK = ('Write a WGSL compute shader.\n\nTask: {spec}\n\nStart from these declarations and keep them as they are:\n```wgsl\n{code}\n```\n\n'
       'The entry point is called `main`. Use core WGSL without extensions. Return the whole shader, with the declarations, in one ```wgsl code block and nothing else.')
worker.WINDOW, worker.ANSWER, generate.LANES, SHOW = 8192, 1000, 8, 1  # SHOW: how many of the three solved tasks that the file holds are shown. Three would fill 3,000 tokens
# whether it sees solved tasks, whether the answer is opened so that it cannot think, and the most tokens a thought may take
worker.ARMS = dict(think=(True, False, worker.WINDOW))


def prompt(tok, row, arm):
    shown, opened, most = worker.ARMS[arm]
    ask = lambda x: ASK.format(spec=x['spec'], code=x['code'])
    before = [dict(question=ask(x), thought=None, answer=f"```wgsl\n{x['answer']}\n```") for x in row['shown'][-SHOW:]] if shown else []
    return quick.prompt(tok, dict(id=row['id'], messages=[dict(role='user', content=NOTES + '\n\n' + ask(row))]), worker.LEVEL, worker.WINDOW, worker.ANSWER + min(most, 2000), before)


worker.prompt = prompt
if __name__ == '__main__':
    import argparse
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('output', type=Path)
    p.add_argument('questions', type=Path)
    p.add_argument('--count', action='store_true', help='print the prompt sizes and stop before the model loads')
    worker.execute(p.parse_args())
