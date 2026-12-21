import hashlib
import json
from pathlib import Path
import tempfile
import unittest

import near_valid


def run(root, adapter, mask, serve, room=40, level='0'):
    for arm in ('near', 'near-think'):
        out = root/(arm + (f'-{mask}' if mask else ''))
        out.mkdir(parents=True)
        lines = ''.join(json.dumps(dict(id=f'q{i}', prompt_sha=f's{i}', prompt_tokens=60 + i, think=dict(room=room), answer='x')) + '\n'
                        for i in range(3))
        (out/'answers.jsonl').write_text(lines)
        inputs = {k: k for k in near_valid.INPUTS} | dict(arm=arm, count=3, level=level)
        (out/'receipt.json').write_text(json.dumps(inputs | dict(
            adapter=adapter, mask=mask, answers=hashlib.sha256(lines.encode()).hexdigest(), serve_ns=serve, peak_bytes=serve,
            cpu_seconds=serve)))
    checks = dict(stock=dict(three_pass=0.0)) | (dict(adapter=dict(three_pass=0.0)) if adapter else {})
    (root/'checks.json').write_text(json.dumps(checks))


class NearValid(unittest.TestCase):
    def pair(self, **swift):
        top = Path(tempfile.mkdtemp())
        run(top/'stock', None, None, 1)
        run(top/'swift', near_valid.ADAPTER, '111', **({'serve': 2} | swift))
        return near_valid.check(top/'stock', top/'swift')

    def test_counts_when_only_costs_differ(self):
        ok, found = self.pair()
        self.assertTrue(ok, found)

    def test_an_input_that_differs_fails(self):
        self.assertFalse(self.pair(level='0.2')[0])

    def test_a_row_that_differs_fails(self):
        self.assertFalse(self.pair(room=41)[0])


if __name__ == '__main__':
    unittest.main()
