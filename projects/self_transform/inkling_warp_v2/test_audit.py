import copy
import json
from pathlib import Path
import unittest
from unittest.mock import patch

import audit

class Test(unittest.TestCase):
    def test_frozen_controls(self):
        control=audit.load('score')
        self.assertTrue(control.primary('"bytes=17-19"', 'bytes=17-19')['exact'])
        for bad in ['bytes=17-19','{"range":"bytes=17-19"}','"bytes=17-19" extra']:
            m=control.primary(bad,'bytes=17-19')
            self.assertTrue(m['ordered_endpoints'])
            self.assertFalse(m['exact'])

    def test_normalization(self):
        log=audit.rows('matched.jsonl')
        for mutation in ('seed','step','norm'):
            bad=copy.deepcopy(log)
            bad[-2][mutation]=123
            with patch('audit.rows',return_value=bad),self.assertRaises(AssertionError):
                audit.matched()

    def test_inverse(self):
        log=audit.rows('inverse.jsonl')
        for field in ('direction','factor','hashes'):
            raw=copy.deepcopy(log)
            step=next(r for r in raw if r['type']=='step')
            if field=='hashes':
                step[field][0]['q']='0'*64
            else:
                step[field]='tampered'
            actual=audit.rows
            with patch('audit.rows',side_effect=lambda f:raw if f=='inverse.jsonl' else actual(f)),self.assertRaises(AssertionError):
                audit.lattice()

    def test_paired(self):
        log=audit.rows('diagnose.jsonl')
        bad=next(r for r in log if r['type']=='answer')
        with patch('audit.rows',return_value=[bad]+log),self.assertRaises(AssertionError):
            audit.diagnostic()

if __name__=='__main__':
    unittest.main()
