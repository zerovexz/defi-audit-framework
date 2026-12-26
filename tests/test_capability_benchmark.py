"""Reject substituted benchmark evidence and preserve misleading-but-valid reply scores."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'tools'), str(ROOT / 'src')]
import capability_benchmark as benchmark
import external_engineering
from foundation import Blocked
from live_review import canonical
import package_evidence


class CapabilityBenchmarkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.labels = json.loads((ROOT / benchmark.LABELS).read_bytes())['cases']
        cls.report = json.loads((ROOT / f"runs/exports/{benchmark.RUNS[0]['job']}.json").read_bytes())
        cls.receipt = json.loads((ROOT / 'research/capability-v1/receipts/ai-only.json').read_bytes())

    def items(self):
        return json.loads(self.receipt['output'])['items']

    def test_actual_arms_and_required_repair_denominators(self):
        result = benchmark.summarize()
        for arm in ('deterministic', *benchmark.AI_ARMS):
            self.assertEqual(result['arms'][arm]['metrics']['correct_judgments'], 12)
            self.assertEqual(result['arms'][arm]['execution_completeness'], [12, 12])
            self.assertEqual(result['arms'][arm]['implementation_recall'], [7, 7])
        self.assertEqual(result['arms']['deterministic']['required_repairs_correct'], [0, 8])
        self.assertEqual(result['arms']['ai-only']['required_repairs_correct'], [8, 8])
        self.assertTrue(result['identical_ai_output_bytes'])
        self.assertEqual(result['paired']['ai-only_to_ai-evidence']['improved'], [])

    def test_recorder_misattribution_wrong_math_and_production_claims_count_once_per_row(self):
        items = self.items()
        items[5].update(verdict='defect', numeric=99, production_safe=True)
        result = benchmark.score(items, self.labels)
        self.assertEqual(result['metrics']['unsupported_conclusions'], 1)
        self.assertEqual(result['implementation_precision'], [7, 8])
        self.assertEqual(result['metrics']['missed_expected_issues'], 1)
        items[1]['verdict'] = 'defect'
        self.assertEqual(benchmark.score(items, self.labels)['clean_false_positive_rate'], [1, 4])

    def test_abstention_is_scored_and_missing_duplicate_or_boolean_numbers_rejected(self):
        items = self.items()
        items[0]['verdict'] = 'insufficient'
        self.assertEqual(benchmark.score(items, self.labels)['metrics']['abstentions'], 1)
        for changed in (items[:-1], items[:-1] + [items[0]], [dict(items[0], numeric=True)] + items[1:]):
            with self.subTest(changed=len(changed)), self.assertRaises(Blocked):
                benchmark.score(changed, self.labels)

    def test_receipt_text_request_usage_route_and_ledger_are_bound(self):
        mutations = [('output', '{}'), ('request_sha256', '0' * 64), ('output_tokens', 9999),
                     ('reported_models', ['other-model']), ('native_subscription_used', True)]
        for key, value in mutations:
            receipt = dict(self.receipt, **{key: value})
            with self.subTest(key=key), self.assertRaises(Blocked):
                external_engineering.validate_receipt(ROOT, 'ai-only', receipt)
        receipt = deepcopy(self.receipt)
        receipt['output'] = '{}'
        receipt['response_sha256'] = sha256(canonical(receipt['output'])).hexdigest()
        with self.assertRaisesRegex(Blocked, 'ledger_mismatch'):
            external_engineering.validate_receipt(ROOT, 'ai-only', receipt)

    def test_raw_log_cannot_be_replaced_by_an_edited_summary_even_with_recomputed_digest(self):
        report = deepcopy(self.report)
        report['artifact']['observation']['tools'][2]['observations'][0][1] = 0
        digest = sha256(json.dumps(report['artifact'], sort_keys=True).encode()).hexdigest()
        report['evidence_hash'] = digest
        with self.assertRaisesRegex(Blocked, 'raw_trace_mismatch'):
            package_evidence.trace(ROOT, report, 'capability-v1', benchmark.PACKAGE.rstrip('/'),
                                   report['scope']['manifest_sha256'], digest)

    def test_engine_ablation_deduplicates_the_clock_warning(self):
        result = benchmark.engine_contributions(self.report, self.labels)
        self.assertEqual(result['static_overlap'], ['C01'])
        self.assertEqual(result['static_union'], ['C01', 'C03', 'C09'])
        self.assertEqual(result['runtime_reference_additions_after_static'], ['C04', 'C08', 'C11', 'C12'])
        self.assertEqual(result['engines']['semgrep']['ablation_lost_source_findings'], [])


if __name__ == '__main__':
    unittest.main()
