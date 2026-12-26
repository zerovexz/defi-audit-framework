"""Proposed unit tests; execution is the local lead's responsibility."""
from copy import deepcopy
import json
import unittest
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from assessment_reconciliation import reconcile


def question(qid='Q1', **changes):
    value = {'id': qid, 'requirement': 'Check the reviewed invariant',
             'scope': 'one supplied scenario', 'assumptions': [], 'unsupported': []}
    value.update(changes)
    return value


def observation(oid='R1', question='Q1', **changes):
    value = {'id': oid, 'question': question, 'method': 'reader-a',
             'kind': 'runtime', 'status': 'pass', 'claim': 'Recorded comparison',
             'witness': 'input=1; actual=2; expected=2',
             'evidence': [{'path': 'original/run.json', 'sha256': 'a' * 64}],
             'dependencies': ['execution-1'], 'source_bound': True, 'spec_bound': True}
    value.update(changes)
    return value


class ReconciliationTests(unittest.TestCase):
    def result(self, rows=(), questions=None):
        return reconcile(list(rows), [question()] if questions is None else questions)

    def test_shared_execution_multiple_readers(self):
        result = self.result([observation(), observation('R2', method='reader-b')])
        self.assertEqual(result['status'], 'bounded_checks_passed')
        overlap = result['dependency_overlap'][0]
        self.assertFalse(overlap['independent'])
        self.assertEqual(overlap['assessment']['methods'], ['reader-a', 'reader-b'])
        self.assertEqual(overlap['original_ids'], ['R1', 'R2'])
        self.assertEqual(len(result['evidence_overlap']), 1)
        self.assertEqual(result['independence'], 'not_established')

    def test_shared_pin_detected_despite_different_dependency_labels(self):
        rows = [observation(), observation('R2', method='reader-b', dependencies=['other'])]
        result = self.result(rows)
        self.assertEqual(result['dependency_overlap'], [])
        self.assertFalse(result['evidence_overlap'][0]['independent'])

    def test_exact_duplicates_retain_ids_without_mutating_input(self):
        rows = [observation(), observation('R2')]
        before = deepcopy(rows)
        result = self.result(rows)
        self.assertEqual(rows, before)
        self.assertEqual(len(result['observations']), 1)
        self.assertEqual(result['duplicate_groups'][0]['original_ids'], ['R1', 'R2'])
        self.assertEqual(result['observations'][0]['original_ids'], ['R1', 'R2'])
        self.assertEqual(result['original_ids'], ['R1', 'R2'])
        self.assertEqual(json.loads(json.dumps(result)), result)
        result['observations'][0]['evidence'][0]['path'] = 'changed'
        self.assertEqual(rows, before)

    def test_ai_and_historical_cannot_confirm_or_supply_execution(self):
        for kind in ('ai', 'historical'):
            with self.subTest(kind=kind):
                advisory = observation('A1', kind=kind, status='violation')
                result = self.result([advisory])
                self.assertEqual(result['confirmed_discrepancies'], [])
                self.assertEqual(result['observations'], [])
                self.assertEqual(result['status'], 'incomplete')
                self.assertEqual(result['advisory_observations'][0]['classification'], 'advisory_only')
                result = self.result([observation(), advisory])
                self.assertEqual(result['status'], 'bounded_checks_passed')
                self.assertFalse(result['conflicts'][0]['affects_assessment_status'])
                overlap = result['dependency_overlap'][0]
                self.assertEqual(overlap['assessment']['original_ids'], ['R1'])
                self.assertEqual(overlap['advisory']['original_ids'], ['A1'])

    def test_source_and_specification_binding_are_separate_gates(self):
        for field, reason in (('source_bound', 'source_binding_missing'),
                              ('spec_bound', 'specification_binding_missing')):
            result = self.result([observation(status='violation', **{field: False})])
            self.assertEqual(result['confirmed_discrepancies'], [])
            self.assertIn(reason, result['observations'][0]['qualification_gaps'])
            self.assertEqual(result['status'], 'incomplete')

    def test_cross_question_scope_isolation(self):
        rows = [observation(), observation('R2', question='Q2', status='violation')]
        result = self.result(rows, [question(), question('Q2', scope='different scope')])
        self.assertEqual(result['conflicts'], [])
        self.assertEqual(result['duplicate_groups'], [])
        self.assertEqual(result['dependency_overlap'], [])
        self.assertEqual(result['questions'][0]['status'], 'bounded_checks_passed')
        self.assertEqual(result['questions'][1]['status'], 'confirmed_discrepancies')
        same = self.result([observation(), observation('R2', question='Q2')],
                           [question(), question('Q2')])
        self.assertEqual(same['duplicate_groups'], [])

    def test_conflict_retains_confirmation_and_cannot_be_voted_away(self):
        rows = [observation(), observation('R2', status='violation')]
        rows += [observation('AI' + str(i), kind='ai') for i in range(6)]
        result = self.result(rows)
        self.assertEqual(result['status'], 'conflict')
        self.assertEqual(result['confirmed_discrepancies'][0]['original_ids'], ['R2'])
        self.assertEqual(result['conflicts'][0]['assessment_pass_ids'], ['R1'])
        self.assertEqual(result['conflicts'][0]['assessment_violation_ids'], ['R2'])
        self.assertEqual(len(result['advisory_observations']), 1)
        self.assertEqual(len(result['advisory_observations'][0]['original_ids']), 6)

    def test_static_and_model_are_not_source_confirmations(self):
        rows = [observation('S', kind='static', status='violation'),
                observation('M', kind='model', status='violation')]
        result = self.result(rows)
        self.assertEqual(result['confirmed_discrepancies'], [])
        self.assertEqual(result['status'], 'incomplete')
        self.assertEqual(result['observations'][1]['classification'], 'model_observation_not_source_proof')
        mixed = self.result([observation(), rows[0]])
        self.assertEqual(mixed['status'], 'conflict')
        self.assertEqual(mixed['confirmed_discrepancies'], [])

    def test_incomplete_and_unsupported_coverage_remain_visible(self):
        for status in ('incomplete', 'unsupported'):
            result = self.result([observation(), observation('U', status=status)])
            self.assertEqual(result['status'], 'incomplete')
            self.assertTrue(result['untested'])
        result = self.result([observation()], [question(unsupported=['concurrency'])])
        self.assertEqual(result['status'], 'incomplete')
        self.assertEqual(result['untested'][0]['reason'], 'declared_unsupported')
        self.assertEqual(result['production_assurance'], 'not_established')

    def test_boolean_spoofs_rejected(self):
        for field in ('source_bound', 'spec_bound'):
            for value in (0, 1, 'true', None):
                with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                    self.result([observation(**{field: value})])

    def test_empty_pins_and_witnesses_never_confirm(self):
        for changes in ({'evidence': []}, {'witness': None}, {'witness': ''}, {'witness': '  '}):
            result = self.result([observation(status='violation', **changes)])
            self.assertEqual(result['confirmed_discrepancies'], [])
            self.assertEqual(result['status'], 'incomplete')

    def test_duplicate_ids_and_unknown_questions_rejected(self):
        cases = [([observation(), observation()], [question()]),
                 ([observation(question='unknown')], [question()]),
                 ([], [question(), question()])]
        for rows, questions in cases:
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                reconcile(rows, questions)

    def test_strict_shapes_enums_and_bounds(self):
        invalid = [observation(extra=True), observation(kind='proof'),
                   observation(status='clean'), observation(claim='x' * 4097),
                   observation(evidence=[{'path': 'x', 'sha256': 'bad'}]),
                   observation(dependencies=('execution-1',)), observation(witness=1),
                   observation(evidence=[{'path': 'x', 'sha256': 'a' * 64, 'extra': 1}])]
        missing = observation()
        del missing['claim']
        for row in invalid + [missing]:
            with self.subTest(row=row), self.assertRaises(ValueError):
                self.result([row])
        for rows, questions in (([observation()] * 1025, [question()]),
                                ([], [question()] * 129),
                                ([], [question(assumptions=['x'] * 33)]),
                                ([], [question(extra=True)])):
            with self.assertRaises(ValueError):
                reconcile(rows, questions)

    def test_empty_inputs_are_not_clean_or_complete(self):
        self.assertEqual(reconcile([], [])['status'], 'incomplete')
        self.assertEqual(self.result()['untested'][0]['reason'], 'no_bound_runtime_result')


if __name__ == '__main__':
    unittest.main()
