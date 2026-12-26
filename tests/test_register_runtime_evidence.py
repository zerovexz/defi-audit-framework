"""Real register envelopes retain native fees and reject binary/projection changes."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
from foundation import Blocked
import requirement_register as register
import advanced_register_evidence as evidence


class RegisterRuntimeEvidence(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.row = evidence.obligation_row()
        self.envelope = json.loads((ROOT / (evidence.BASE + 'envelope.json')).read_bytes())
        for reference in self.envelope['bindings'].values():
            self.copy(reference)
        for key, extra in (('build', 'binary'), ('recorder', 'source'), ('grader', 'source')):
            document = json.loads((self.root / self.envelope['bindings'][key]['path']).read_bytes())
            self.copy(document[extra])

    def copy(self, reference):
        destination = self.root / reference['path']
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes((ROOT / reference['path']).read_bytes())

    def grade(self, envelope=None):
        raw = register._canonical(envelope or self.envelope)
        path = 'envelope.json'
        (self.root / path).write_bytes(raw)
        return register._validate_envelope(self.root, {'path': path, 'sha256': sha256(raw).hexdigest()}, self.row)

    def test_real_projection_has_17_accepted_and19_rejected_outcomes(self):
        self.assertEqual(self.grade()['stage'], 5)
        observations = evidence.read(self.envelope['bindings']['observations'])
        self.assertEqual((len(observations['accepted']), len(observations['rejected'])), (17, 19))
        self.assertTrue(all(row['pre_state'] == row['post_state'] for row in observations['rejected']))
        self.assertTrue(all(row['payer_before']['lamports'] - row['payer_after']['lamports'] == row['fee']
                            for row in observations['fee_records']))

    def test_changed_executed_binary_invalidates_runtime_binding(self):
        build = json.loads((self.root / self.envelope['bindings']['build']['path']).read_bytes())
        path = self.root / build['binary']['path']
        path.write_bytes(path.read_bytes() + b'\0')
        with self.assertRaisesRegex(Blocked, 'digest_mismatch'):
            self.grade()

    def test_changed_obligation_does_not_inherit_approval(self):
        self.row = dict(self.row, obligation_sha256='0' * 64)
        with self.assertRaisesRegex(Blocked, 'obligation_mismatch'):
            self.grade()

    def test_registered_projection_must_be_exactly_unchanged_on_rejection(self):
        changed = deepcopy(self.envelope)
        reference = changed['bindings']['observations']
        observations = json.loads((self.root / reference['path']).read_bytes())
        account = observations['rejected'][0]['post_state']['tracked_nonpayer_accounts'][-1]
        account['lamports'] -= 1
        raw = register._canonical(observations)
        (self.root / reference['path']).write_bytes(raw)
        reference['sha256'] = sha256(raw).hexdigest()
        with self.assertRaisesRegex(Blocked, 'rejection_did_not_preserve'):
            self.grade(changed)


if __name__ == '__main__':
    unittest.main()
