"""Fail closed on state corruption even when all answer strings are unchanged."""
import json
from pathlib import Path
import tempfile
import unittest

from evaluate_combo import stream, validate


class TraceTests(unittest.TestCase):
    def setUp(self):
        self.events=stream('c2.jsonl')

    def changed(self, kind, index=0):
        return [e for e in self.events if e['type']==kind][index]

    def rejected(self):
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/'changed'
            f.write_text(''.join(json.dumps(r)+'\n' for r in self.events))
            with self.assertRaises(AssertionError):
                validate([f])

    def test_survivor(self):
        self.changed('move',2)['hashes'][0]['q']='bad'
        self.rejected()

    def test_wrong_active_state_in_both_places(self):
        for i in [0,2]:
            self.changed('move',i)['hashes'][0]['q']='bad'
        self.rejected()

    def test_row_restore(self):
        self.changed('swap',1)['after'][2]='bad'
        self.rejected()

    def test_final_scale(self):
        self.changed('move',3)['hashes'][1]['scale']='bad'
        self.rejected()

    def test_duplicate(self):
        self.events.insert(-1,self.changed('answer'))
        self.rejected()

    def test_provider_activity(self):
        self.events[-1]['end']='changed'
        self.rejected()

    def test_unedited_replay(self):
        self.changed('reset')['text']='changed'
        self.rejected()
