"""Prevent silent upstream semantic changes from bypassing Linux adaptation."""
import hashlib
import json
import unittest
from pathlib import Path
class UpstreamContract(unittest.TestCase):
    def test_upstream_behavior_reviewed(self):
        root=Path(__file__).resolve().parents[2]
        if not (root/'Sources').exists():self.skipTest('Installed bundle: upstream audit already performed during qualification')
        for name,expected in json.loads((root/'linux/upstream-contracts.json').read_text()).items():
            with self.subTest(source=name):
                self.assertEqual(hashlib.sha256((root/name).read_bytes()).hexdigest(),expected,
                             name+' changed upstream: adapt Linux behavior, review formats and update the audited contract before publication')
