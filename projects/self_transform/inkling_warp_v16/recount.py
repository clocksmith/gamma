"""Rebuild demonstration-queue records with explicit separation of GPU and host actions."""
from pathlib import Path
from contextlib import redirect_stdout
from io import StringIO
from tempfile import TemporaryDirectory
import argparse
import json
import subprocess
import sys

from check_stream import audit
from check_early import inspect
from tables import tables
from score import read

BASE=Path(__file__).resolve().parent


def table(name):
    with redirect_stdout(StringIO()) as b:
        tables(name)
    return b.getvalue().replace(
      'Both answers must be right.',
      '**Only the base row in the first table ran on the GPU worker. It includes the demonstrations for this queue. '
      'The other rows are CPU replays on those states, with exactly the preceding feedback. '
      'Timing in the shared worker section excludes these secondary corrections.**\n\nBoth answers must be right.',1)


def check(name,rows):
    root=BASE/'receipts/queues'
    inspect(BASE,name)
    with TemporaryDirectory() as tmp:
        work=Path(tmp)/'unpacked'
        with redirect_stdout(StringIO()):
            audit(root/(name+'.zip'),root/(name+'.json'),work,rows)
        d=read(work/'stream/grade.json')['arms']
        print('WebGPU given demonstrations',d['base']['joint'])
        print('On recorded states',{k:v['joint'] for k,v in d.items() if k!='base'})
        print('Output row replay',{k:v['joint'] for k,v in read(work/'replay/grade.json')['outcomes'].items()})
        copy=Path(tmp)/'overlap.json'
        modes=['plain','cache']+(['retrieve'] if name=='retrieve' else [])
        subprocess.run([sys.executable,'-B',str(BASE/'paired.py'),str(root),
                       str(BASE/'receipts/ordinary/predictions.json'),str(work/'work/truth.json'),
                       str(copy),*modes],check=True,stdout=subprocess.PIPE)
        assert read(copy)==read(root/(name+'-overlap.json'))
        assert (BASE/(name.upper()+'-TABLES.md')).read_text()==table(name)
        print('Verified schedule, grades, costs, early files, paired contrasts, and all tables.')
        print('Independent Node check on native rows', 'passed' if rows else 'omitted')


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions')
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode',choices=['cache','retrieve'])
    parser.add_argument('--rows',type=Path)
    args=parser.parse_args()
    check(args.mode,args.rows)
