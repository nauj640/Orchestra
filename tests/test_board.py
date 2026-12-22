import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'global/skills/orquestar'))
from mission import board_info


class BoardTest(unittest.TestCase):
    def test_closed(self):
        task = dict(status='DONE', history=[dict(event='DONE', at='first'),
                                           dict(event='DONE', at='last')])
        self.assertEqual(board_info(task, None)['closedAt'], 'last')
        task['status'] = 'PENDING'
        self.assertIsNone(board_info(task, None)['closedAt'])

    def test_spec(self):
        self.assertEqual(board_info(dict(reads=['docs/specs/005-plan.md']), 'Spec 009')['specName'], 'Spec 005')
        self.assertEqual(board_info(dict(spec='Combate'), 'Spec 001')['specName'], 'Combate')
        self.assertIsNone(board_info(dict(reads=['spec-004.md', 'spec_005.md']), 'Spec 009')['specName'])
        self.assertEqual(board_info({}, 'Mission Control'), dict(specName=None, closedAt=None))
