"""Independent reward accounting and negative-control tamper checks."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from foundation import Blocked
import reward_epochs_evidence as rewards


class RewardEpochTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reports = {job: json.loads((ROOT / f'runs/exports/{job}.json').read_bytes()) for job in rewards.RUNS}

    def setUp(self):
        self.report = deepcopy(next(iter(self.reports.values())))

    def grade_rehashed(self):
        digest = sha256(json.dumps(self.report['artifact'], sort_keys=True).encode()).hexdigest()
        self.report['evidence_hash'] = digest
        return rewards.grade(ROOT, self.report, digest)

    def change_raw_and_summary(self, row_index, column, value):
        forge = self.report['artifact']['observation']['tools'][2]
        forge['observations'][row_index][column] = value
        raw = json.loads(forge['stdout'])
        test = next(iter(raw.values()))['test_results']['test_RecordObservations()']
        test['logs'][row_index]['data'] = '0x' + ''.join(f'{n:064x}' for n in forge['observations'][row_index])
        forge['stdout'] = json.dumps(raw)

    def test_two_runs_match_56_measurements_and_two_actual_source_controls(self):
        result = rewards.published(ROOT, self.reports.__getitem__)
        self.assertEqual(result['accepted_measurements'], [56, 56])
        self.assertEqual(result['matched_source_defect_controls'], [2, 2])
        self.assertEqual([row['observed'] for row in result['source_defect_controls']], [75, 26])
        self.assertEqual(len(result['checks']), 56)

    def test_rehashed_raw_and_summary_corruption_fails_independent_reference(self):
        self.change_raw_and_summary(9, 1, 75)
        result = self.grade_rehashed()
        self.assertEqual(result['status'], 'mismatch')
        self.assertEqual(result['failures'][0]['check'], 'reweight-accrued_a')

    def test_missing_negative_control_cannot_pass_as_correct_implementation(self):
        self.change_raw_and_summary(56, 1, 40)
        result = self.grade_rehashed()
        self.assertEqual(result['matched_source_defect_controls'], [1, 2])
        self.assertEqual(result['status'], 'mismatch')

    def test_arbitrary_negative_value_does_not_count_as_the_expected_source_mutation(self):
        self.change_raw_and_summary(56, 1, 74)
        self.assertEqual(self.grade_rehashed()['matched_source_defect_controls'], [1, 2])

    def test_recorder_expected_values_cannot_replace_the_external_reference(self):
        self.change_raw_and_summary(9, 2, 75)
        with self.assertRaisesRegex(Blocked, 'recorder_operand_mismatch'):
            self.grade_rehashed()

    def test_scope_tools_and_containment_do_not_inherit_success(self):
        self.report['scope']['network'] = 0
        with self.assertRaisesRegex(Blocked, 'scope_mismatch'):
            self.grade_rehashed()
        self.report['scope']['network'] = False
        self.report['artifact']['observation']['containment']['egress_denied'] = 1
        with self.assertRaisesRegex(Blocked, 'containment_unverified'):
            self.grade_rehashed()

    def test_duplicate_tool_and_incomplete_log_rejected(self):
        tools = self.report['artifact']['observation']['tools']
        tools.append(deepcopy(tools[-1]))
        with self.assertRaisesRegex(Blocked, 'execution_incomplete'):
            self.grade_rehashed()
        tools.pop()
        tools[-1]['stdout'] = '{}'
        with self.assertRaisesRegex(Blocked, 'raw_trace_mismatch'):
            self.grade_rehashed()

    def test_wrong_execution_input_cannot_borrow_the_approved_scope(self):
        self.report['artifact']['input_sha256'] = '0' * 64
        with self.assertRaisesRegex(Blocked, 'input_digest_mismatch'):
            self.grade_rehashed()


if __name__ == '__main__':
    unittest.main()
