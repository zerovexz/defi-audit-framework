"""No-network tests for persistent dispatch limits and terminal-usage overruns."""
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
import external_engineering as broker
from foundation import Blocked


class ExternalEngineeringTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(dir=ROOT / 'runs')
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        (self.root / 'runs').mkdir()
        folder = self.root / 'research/capability-v1/requests'
        folder.mkdir(parents=True)
        (folder / 'trial.json').write_text(json.dumps({'system': 'Local test.', 'input': 'Synthetic.', 'output_tokens': 32}))

    def test_active_unreconciled_and_duplicate_requests_block_without_changing_rows(self):
        with closing(broker.ledger(self.root)) as db:
            broker.reserve(db, 'first', 'a' * 64)
            for state in ('active', 'unreconciled'):
                db.execute('UPDATE external_engineering_job SET state=?', (state,))
                with self.assertRaises(Blocked):
                    broker.reserve(db, 'second', 'b' * 64)
                self.assertEqual(db.execute('SELECT COUNT(*) FROM external_engineering_job').fetchone()[0], 1)
            db.execute("UPDATE external_engineering_job SET state='completed'")
            with self.assertRaisesRegex(Blocked, 'already_dispatched'):
                broker.reserve(db, 'first', 'a' * 64)

    def test_study_ceiling_is_enforced_even_for_completed_requests(self):
        with closing(broker.ledger(self.root)) as db:
            for i in range(broker.MAX_REQUESTS):
                broker.reserve(db, str(i), 'a' * 64)
                db.execute("UPDATE external_engineering_job SET state='completed'")
            with self.assertRaisesRegex(Blocked, 'study_limit'):
                broker.reserve(db, 'one-more', 'a' * 64)

    def test_overrun_is_preserved_rejected_and_stops_the_next_dispatch(self):
        frames = [
            {'model': broker.MODEL, 'choices': [{'index': 0, 'delta': {'content': '{"pass":true}'}, 'finish_reason': None}]},
            {'model': broker.MODEL, 'choices': [{'index': 0, 'delta': {}, 'finish_reason': 'stop'}]},
            {'model': broker.MODEL, 'choices': [], 'usage': {'prompt_tokens': 11, 'completion_tokens': 40, 'total_tokens': 51}},
        ]
        payload = b''.join(b'data: ' + json.dumps(frame).encode() + b'\n\n' for frame in frames) + b'data: [DONE]\n\n'
        with patch.object(broker, 'ensure_route_enabled'), patch.object(broker, 'credential', return_value='test-value'), patch.object(broker.http.client, 'HTTPSConnection') as connection:
            response = connection.return_value.getresponse.return_value
            response.status = 200
            response.getheader.return_value = 'text/event-stream'
            response.read1.side_effect = [payload, b'']
            receipt = broker.run(self.root, 'trial')
            self.assertEqual(receipt['status'], 'unreconciled')
            self.assertEqual(receipt['code'], 'usage_exceeds_reservation')
            self.assertEqual(receipt['output_tokens'], 40)
            self.assertNotIn('output', receipt)
            assignment = self.root / 'research/capability-v1/requests/trial.json'
            assignment.with_name('next.json').write_bytes(assignment.read_bytes())
            with self.assertRaisesRegex(Blocked, 'unreconciled'):
                broker.run(self.root, 'next')
            self.assertEqual(connection.return_value.request.call_count, 1)
        with closing(sqlite3.connect(self.root / 'runs/ai-spend.sqlite3')) as db:
            self.assertEqual(db.execute('SELECT state,output_tokens FROM external_engineering_job').fetchall(), [('unreconciled', 40)])

    def test_assignments_reject_boolean_budgets_and_extra_tools(self):
        path = self.root / 'research/capability-v1/requests/trial.json'
        for value in ({'system': '', 'input': '', 'output_tokens': True},
                      {'system': '', 'input': '', 'output_tokens': 32, 'tools': ['shell']}):
            path.write_text(json.dumps(value))
            with self.assertRaises(Blocked):
                broker.request(self.root, 'trial')


if __name__ == '__main__':
    unittest.main()
