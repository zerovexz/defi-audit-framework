"""Reject changed and unsupported Mutmut pilot receipts."""
import copy
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]

from foundation import Blocked
from mutmut_assurance import RUNS, grade


class MutmutAssuranceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from phase2 import Queue
        import assessment
        cls.queue = Queue(ROOT / 'runs/queue.sqlite3')
        cls.reports = {job: assessment.report(cls.queue, job) for job in RUNS}

    @classmethod
    def tearDownClass(cls):
        cls.queue.db.close()

    def test_independent_pilot_matches_held_labels(self):
        result = grade(ROOT, self.reports)
        self.assertEqual(result['weak'], {'killed': 1, 'survived': 1, 'score': '1/2'})
        self.assertEqual(result['strong'], {'killed': 2, 'survived': 0, 'score': '2/2'})
        self.assertEqual(len(result['jobs']), 3)

    def test_recorder_totals_must_match_individual_sessions(self):
        reports = copy.deepcopy(self.reports)
        tool = next(row for row in reports[next(iter(RUNS))]['artifact']['observation']['tools']
                    if row['tool'] == 'mutmut')
        tool['outcomes']['weak']['timeout'] = 1
        with self.assertRaisesRegex(Blocked, 'mutmut_totals_mismatch'):
            grade(ROOT, reports)

    def test_completed_job_must_match_its_exact_project_scope(self):
        reports = copy.deepcopy(self.reports)
        reports[next(iter(RUNS))]['scope']['project'] = 'astra-mutmut-r5'
        with self.assertRaisesRegex(Blocked, 'mutmut_scope_or_artifact_mismatch'):
            grade(ROOT, reports)

    def test_teardown_failure_cannot_be_graded_as_a_mutant_kill(self):
        reports = copy.deepcopy(self.reports)
        tool = next(row for row in reports[next(iter(RUNS))]['artifact']['observation']['tools']
                    if row['tool'] == 'mutmut')
        observation = next(row for row in tool['checks'] if row['suite'] == 'weak' and row['case'] == 'debit')['observed']
        observation['reports'].append(['test_debit', 'teardown-failed'])
        with self.assertRaisesRegex(Blocked, 'mutmut_labeled_outcome_mismatch'):
            grade(ROOT, reports)

    def test_unknown_run_cannot_extend_the_approved_run_set(self):
        reports = dict(self.reports, **{'0' * 32: {}})
        with self.assertRaisesRegex(Blocked, 'mutmut_run_set_changed'):
            grade(ROOT, reports)

    def test_unrelated_assertion_cannot_count_as_a_kill(self):
        reports = copy.deepcopy(self.reports)
        tool = next(row for row in reports[next(iter(RUNS))]['artifact']['observation']['tools']
                    if row['tool'] == 'mutmut')
        observation = next(row for row in tool['checks'] if row['suite'] == 'weak' and row['case'] == 'debit')['observed']
        observation['reports'][0][2]['message'] = 'unrelated assertion'
        with self.assertRaisesRegex(Blocked, 'mutmut_labeled_outcome_mismatch'):
            grade(ROOT, reports)

    def test_wrong_executed_module_identity_is_rejected(self):
        reports = copy.deepcopy(self.reports)
        tool = next(row for row in reports[next(iter(RUNS))]['artifact']['observation']['tools']
                    if row['tool'] == 'mutmut')
        observation = next(row for row in tool['checks'] if row['suite'] == 'weak' and row['case'] == 'debit')['observed']
        observation['module_origin'] = '/scratch/original/arithmetic.py'
        with self.assertRaisesRegex(Blocked, 'mutmut_labeled_outcome_mismatch'):
            grade(ROOT, reports)


if __name__ == '__main__':
    unittest.main()
