"""Exercise the independent System Program reference against both archived receipts."""
import copy
from hashlib import sha256
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from foundation import Blocked
import litesvm_evidence as ledger
import model_scope


class SystemTransferTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reports = {job: json.loads((ROOT / f'runs/exports/{job}.json').read_bytes())
                       for job in (ledger.JOB, ledger.REPEAT)}

    def setUp(self):
        self.report = copy.deepcopy(self.reports[ledger.JOB])
        self.observation = self.report['artifact']['observation']
        self.tool = self.observation['tools'][-1]

    def reject_rehashed(self, reason):
        # Give the altered data a matching digest to test the semantic checks independently.
        digest = sha256(json.dumps(self.report['artifact'], sort_keys=True).encode()).hexdigest()
        self.report['evidence_hash'] = digest
        with self.assertRaisesRegex(Blocked, reason):
            ledger.grade(ROOT, self.report, ledger.JOB, digest)

    def test_published_runs_match_without_doubling_the_label_count(self):
        result = ledger.published(ROOT, self.reports.__getitem__)
        self.assertEqual(len(result['checks']), 26)
        self.assertEqual(result['repeat']['job'], ledger.REPEAT)
        self.assertEqual(result['transcript_sha256'], '4392f60ba394eab970207d25d33ea5932422bb3e05055ac612c44a063c76ee15')

    def test_standalone_profile_and_exact_project(self):
        self.assertNotIn('litesvm', model_scope.selection(['P'])['engines'])
        with self.assertRaises(Blocked):
            model_scope.selection(['P'], ['rust', 'litesvm'])
        self.report['scope']['project'] = 'different-project'
        self.reject_rehashed('scope_mismatch')

    def test_unverified_receipt_and_changed_bytes(self):
        self.report['artifact_verified'] = False
        with self.assertRaisesRegex(Blocked, 'artifact_mismatch'):
            ledger.grade(ROOT, self.report, ledger.JOB, ledger.DIGEST)
        self.report['artifact_verified'] = True
        self.tool['wall_ms'] += 1
        with self.assertRaisesRegex(Blocked, 'artifact_mismatch'):
            ledger.grade(ROOT, self.report, ledger.JOB, ledger.DIGEST)

    def test_containment_requires_all_seven_boolean_results(self):
        self.observation['containment']['egress_denied'] = 1
        self.reject_rehashed('scope_mismatch')
        del self.observation['containment']['egress_denied']
        self.reject_rehashed('scope_mismatch')

    def test_executable_pin_and_duplicate_tool(self):
        self.tool['source']['binary_sha256'] = '0' * 64
        self.reject_rehashed('runtime_mismatch')
        self.tool['source']['binary_sha256'] = ledger.BINARY
        self.observation['tools'].append(self.tool)
        self.reject_rehashed('runtime_mismatch')

    def test_identity_owner_fee_preview_rollback_and_multiplicity(self):
        original = self.tool['stdout']
        third = ledger.ACCOUNTS['third']
        for before, after in [(third, ledger.ACCOUNTS['recipient']), (ledger.OWNER, '2' * 32),
                              ('simulate ok 5000', 'simulate ok 4999'), ('send custom 5000 1 1', 'send custom 5000 0 1'),
                              ('999994983', '999994984'), ('unchanged rollback true', 'unchanged rollback false'),
                              (f'after_simulation third {third} 1000000000', f'after_simulation third {third} 1000000009'),
                              (f'after_send third {third} 1000000000', f'after_send third {third} 1000000009'),
                              ('unchanged success true\n', ''), ('unchanged success true', 'unchanged success true\n' * 2)]:
            with self.subTest(before=before):
                self.assertIn(before, original)
                self.tool['stdout'] = original.replace(before, after)
                self.reject_rehashed('observation_mismatch')

    def test_fee_only_rollback_must_also_match_worker_summary(self):
        self.tool['checks'][1]['deltas'] = [-5009, 0, 9]
        self.reject_rehashed('observation_mismatch')
