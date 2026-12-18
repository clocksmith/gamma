"""Verify public evidence without weights, a GPU, a network, or a call to either model."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic

from common import check, inputs, sha
from diagnostics import analyze
from forecast import evaluate as forecast
from ledger import compute, load
from polarity import breakdown
from score import evaluate
from split import split

HERE = Path(__file__).resolve().parent
EVIDENCE = HERE/'evidence'


def verify_list(path, directory):
    rows = path.read_text().splitlines()
    check(rows and len(rows) == len(set(rows)), 'invalid list '+path.name)
    for row in rows:
        digest, rel = row.split('  ', 1)
        check(sha(directory/rel) == digest, rel)
    return len(rows)


def verify_data(root):
    for name, digest in load(HERE, 'CASES.json').items():
        check(sha(root/name) == digest, name)
    with TemporaryDirectory() as temp:
        base = Path(temp)
        source = root/'author/generate.py'
        check(sha(source) == '23072d943b077410c352b107282e4ee6332c829cf23e1fe9b7c4e739b22330fd',
              'case author source')
        shutil.copyfile(source, base/'generate.py')
        subprocess.run([sys.executable, '-I', '-B', base/'generate.py'], cwd=base, check=True)
        for file in ('inputs.jsonl', 'labels.json'):
            check(sha(base/file) == sha(root/'author'/file), 'case regeneration')
        # The judge saw exactly the author's final requests.
        (base/'judge').mkdir()
        shutil.copytree(root/'author', base/'author')
        shutil.copyfile(root/'author/inputs.jsonl', base/'judge/final.jsonl')
        for f in ('labels.json', 'ambiguous.json'):
            shutil.copyfile(root/'judge'/f, base/'judge'/f)
        split(base, base/'split')
        check(sha(base/'split/pins.json') == sha(HERE/'CASES.json'), 'case preparation')


def verify(root, phase):
    inputs(root/(phase+'.jsonl'), phase)
    costs = compute(root, phase)
    check(costs == load(root, phase+'-costs.json'), 'lifecycle ledger')
    check(costs['actual']['inputs'] == sha(root/(phase+'.sha256')), 'data receipt')
    verify_list(root/(phase+'.sha256'), root)
    check(load(root, phase+'/local/receipt.json')['fit'] == load(root, 'lenses.json'), 'lens receipts')
    report = evaluate(root, phase)
    check(report == load(root, 'teaching.json' if phase == 'teach' else 'report.json'), 'report')
    if phase == 'test':
        extra = analyze(load(root, 'decisions.json'), load(root, 'test.json'), report)
        check(extra == load(root, 'diagnostics.json'), 'analysis')
        predicted = forecast(load(root, 'decisions.json'), load(root, 'test.json'))
        check(predicted == load(root, 'forecast.json'), 'gains')
        polarity = breakdown(load(root, 'decisions.json'), load(root, 'test.json'))
        check(polarity == load(root, 'polarity.json'), 'conditional reference')
        for method, stats in polarity['by_arm'].items():
            ref = report['summary']['methods'][method]
            for new, original in [('wrong', 'local_errors_touched'), ('repairs', 'possible_repairs'),
                                  ('losses', 'possible_losses'), ('items', 'calls')]:
                check(stats['Yes'][new] + stats['No'][new] == ref[original], 'answer split')
    print(phase, 'verified', report['summary']['requests'], 'requests', flush=True)


def main(stage):
    start = monotonic()
    check(stage in ('teach', 'test', 'all'), 'use teach, test or all')
    files = ['FREEZE.sha256', 'FITTED.sha256']
    if stage != 'teach':
        files.extend(['SELECTED.sha256', 'DECIDED.sha256'])
    if stage == 'all':
        files.append('RESULT.sha256')
    n = sum(verify_list(HERE/f, HERE) for f in files)
    print('verified manifest entries', n)
    with TemporaryDirectory() as temp:
        subprocess.run(['bash', HERE/'stage.sh', Path(temp)/'worker'], check=True)
    verify(EVIDENCE, 'teach')
    if stage != 'teach':
        verify_data(EVIDENCE)
        verify(EVIDENCE, 'test')
        with TemporaryDirectory() as work:
            page = Path(work)/'decisions.html'
            subprocess.run([sys.executable, '-B', HERE/'view/build.py', page], check=True)
            check(sha(page) == sha(HERE/'view/decisions.html'), 'decision inspector')
    subprocess.run(['node', HERE/'crosscheck.mjs', EVIDENCE, stage], check=True)
    if stage == 'all':
        with TemporaryDirectory() as temp:
            subprocess.run(['bash', HERE/'live/stage.sh', Path(temp)/'resident'], check=True)
        sys.path.insert(0, str(HERE/'live'))
        from verify_live import audit
        folder = HERE/'live/evidence'
        check(audit(EVIDENCE, folder) == json.loads((folder/'audit.json').read_bytes()), 'live replay')
        print('verified two-model replay')
    print('elapsed seconds', round(monotonic()-start, 3))


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else 'all')
