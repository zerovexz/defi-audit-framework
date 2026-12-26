"""Check benchmark custody and abstention semantics without a model call."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tools'), str(ROOT / 'src')]
import product_evaluation
import workflow_evidence


class ProductEvaluationTests(unittest.TestCase):
    def test_saved_case_sets_include_incomplete_and_unassessed_controls(self):
        result = product_evaluation.score()
        deterministic = result['arms']['deterministic']
        self.assertEqual(deterministic['correct_judgments'], 14)
        self.assertEqual(deterministic['appropriate_abstentions'], [9, 9])
        for arm in ('standalone-ai', 'ai-evidence', 'reviewed-ai'):
            self.assertEqual(result['arms'][arm]['completed'], 0)
            self.assertEqual(result['arms'][arm]['status'], 'not_run')

    def test_recorder_operands_cannot_define_the_independent_financial_expectation(self):
        plan, report = product_evaluation.materialize('accepted', 'recorder-operands')
        original = deepcopy(plan)
        result = product_evaluation.deterministic(plan, report, 'recorder-operands')
        self.assertEqual((result['verdict'], result['numeric']), ('satisfied', 0))
        self.assertEqual(plan, original)

    def test_false_preconditions_are_not_counted_as_verified_behavior(self):
        plan, report = product_evaluation.materialize('accepted', 'false-precondition')
        result = product_evaluation.deterministic(plan, report, 'false-precondition')
        self.assertEqual(result['verdict'], 'not_applicable')
        self.assertIsNone(result['numeric'])
        scoped = workflow_evidence.conclusion({'checks': [{'id': 'guarded', 'purpose': 'assessment',
                                               'status': 'not_applicable'}]}, {}, [])
        self.assertEqual(scoped['checked_scope_status'], 'not_applicable')


if __name__ == '__main__':
    unittest.main()
