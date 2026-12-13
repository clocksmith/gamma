"""Verify free-text failures remain invalid and the selection traces stay paired."""
import json
from pathlib import Path
import tempfile
import unittest
from dispatch_score import events,evaluate


class SelectTests(unittest.TestCase):
    def test_rejected_command_has_no_swap(self):
        trace=events('d1.jsonl')
        self.assertFalse(any(x['type']=='swap' for x in trace))
        self.assertFalse(evaluate('d1.jsonl')['gate'])

    def test_invented_acceptance(self):
        trace=events('d1.jsonl')
        next(x for x in trace if x.get('name')=='0/compile')['text']='gold silver'
        with tempfile.TemporaryDirectory() as d:
            bad=Path(d)/'bad'
            bad.write_text(''.join(json.dumps(row)+'\n' for row in trace))
            with self.assertRaises(AssertionError):
                evaluate(bad)

    def test_score_argmax_required(self):
        trace=events('h1.jsonl')
        record=next(x for x in trace if x.get('name')=='0/compile')
        record['text']='KEEP' if record['text']!='KEEP' else 'invalid'
        with tempfile.TemporaryDirectory() as d:
            bad=Path(d)/'changed'
            bad.write_text(''.join(json.dumps(row)+'\n' for row in trace))
            with self.assertRaises(AssertionError):
                evaluate(bad,True)

    def test_cache_requires_each_hit(self):
        from cached_score import compare
        records=events('k2.jsonl')
        next(r for r in reversed(records) if r.get('arm')=='prompted')['cache']['reusedTokens']=0
        with tempfile.TemporaryDirectory() as d:
            bad=Path(d)/'no-hit'
            bad.write_text(''.join(json.dumps(row)+'\n' for row in records))
            self.assertFalse(compare(bad)['eligible'])
