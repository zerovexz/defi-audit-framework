"""Exercise approval, measurement integrity and product conclusions with real saved artifacts."""
from contextlib import closing
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
import assessment
import assessment_workflow as workflow
from foundation import Blocked
from phase2 import Queue
import package_compatibility
import verification
import workflow_advisory
import workflow_evidence
import workflow_plan


class WorkflowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inputs = json.loads((ROOT / 'research/product-cycle1/inputs.json').read_bytes())
        cls.binding = cls.inputs['workflows']['accepted']
        cls.plan = workflow_plan.read(ROOT, cls.binding['path'], cls.binding['sha256'])

    def setUp(self):
        self.directory = tempfile.TemporaryDirectory(dir=ROOT / 'runs')
        self.addCleanup(self.directory.cleanup)
        self.queue = Queue(Path(self.directory.name) / 'queue.sqlite3')
        self.addCleanup(self.queue.db.close)

    def test_preview_makes_no_queue_and_requires_exact_approval(self):
        result = workflow_plan.preview(self.plan)
        self.assertEqual(result['status'], 'ready')
        self.assertEqual(result['packages']['book']['compatibility']['dependency_resolution'], 'closed_source_map_no_import_callback_no_network')
        self.assertNotIn('product_workflow', [r[0] for r in self.queue.db.execute("SELECT name FROM sqlite_master WHERE type='table'")])
        with self.assertRaisesRegex(Blocked, 'digest_mismatch'):
            workflow_plan.read(ROOT, self.binding['path'], '0' * 64)

    def test_queue_is_reused_and_resume_does_not_resubmit_the_package(self):
        identity = workflow.start(ROOT, self.queue, self.binding['path'], self.binding['sha256'], assessment.attach_scope)
        calls = []
        for _ in range(2):
            workflow.execute(ROOT, self.queue, identity, lambda q, root, job: calls.append(job), assessment.attach_scope)
        self.assertEqual(len(calls), 2)
        self.assertEqual(len(set(calls)), 1)
        self.assertEqual(self.queue.db.execute('SELECT COUNT(*) FROM task').fetchone()[0], 1)
        result = workflow.report(ROOT, self.queue, identity, lambda job: assessment.report(self.queue, job))
        self.assertEqual(result['conclusion']['status'], 'incomplete')
        self.assertEqual(result['analysis']['status_counts'], {'incomplete': 76})

    def test_approval_change_blocks_execution_before_dispatch(self):
        identity = workflow.start(ROOT, self.queue, self.binding['path'], self.binding['sha256'], assessment.attach_scope)
        altered = deepcopy(self.plan)
        altered['document']['description'] += ' changed'
        with patch.object(workflow_plan, 'read', return_value=altered), self.assertRaisesRegex(Blocked, 'approval_changed'):
            workflow.execute(ROOT, self.queue, identity, lambda *_: self.fail('dispatched'), assessment.attach_scope)

    def test_wrong_units_rejected_before_a_job_can_run(self):
        plan = deepcopy(self.plan['assertions'])
        plan['packages']['book']['measurements']['reserved-liability']['unit'] = 'shares'
        requirements = {row['requirement'] for row in plan['checks']}
        with self.assertRaisesRegex(Blocked, 'mixed_units'):
            verification.validate(plan, requirements)

    def test_interrupted_scheduling_is_visible_and_can_resume_without_losing_the_plan(self):
        with patch.object(workflow, 'schedule', side_effect=Blocked('interrupted')):
            with self.assertRaises(Blocked):
                workflow.start(ROOT, self.queue, self.binding['path'], self.binding['sha256'], assessment.attach_scope)
        identity = self.queue.db.execute('SELECT id FROM product_workflow').fetchone()[0]
        result = workflow.report(ROOT, self.queue, identity, lambda _: self.fail('no task scheduled'))
        self.assertEqual(result['conclusion']['status'], 'incomplete')
        self.assertIn('job_not_scheduled', result['packages']['book']['evidence_error'])
        workflow.execute(ROOT, self.queue, identity, lambda *_: None, assessment.attach_scope)
        self.assertEqual(self.queue.db.execute('SELECT COUNT(*) FROM task').fetchone()[0], 1)


class DependencyCompatibilityTests(unittest.TestCase):
    def test_comment_and_string_imports_do_not_become_dependencies(self):
        text = '''// import "not-a-file.sol";
        string constant note = "import another.sol";
        /* import "also-not-a-file.sol"; */
        import {A as B} from "../contracts/A.sol";
        import "library/B.sol" as B;
        '''
        self.assertEqual(package_compatibility.imports(text), ['../contracts/A.sol', 'library/B.sol'])
        self.assertEqual(package_compatibility.resolve('checks/Record.t.sol', '../contracts/A.sol'), 'contracts/A.sol')

    def test_network_windows_and_escaping_imports_are_rejected(self):
        for name in ('https://example.test/a.sol', 'C:/a.sol', '../../../a.sol', '/a.sol', 'a\\b.sol'):
            with self.subTest(name=name), self.assertRaises(Blocked):
                package_compatibility.resolve('contracts/A.sol', name)


class OpinionBoundaryTests(unittest.TestCase):
    def result(self):
        return {'id': 'a' * 32, 'assessment_sha256': 'b' * 64, 'analysis': {'checks': [
            {'id': 'preserve-claim', 'purpose': 'assessment', 'status': 'violated', 'evidence_kind': 'implementation',
             'left': 0, 'right': 20, 'unit': 'units', 'comparison': 'equal', 'observations': {},
             'assumptions': 'One failed callback.', 'limit': 'Measured lifecycle.'}]},
             'conclusion': {'status': 'violations_found', 'unassessed': []}}

    def test_contradiction_is_retained_without_overwriting_evidence(self):
        result = self.result()
        before = deepcopy(result)
        opinion = {'assessment_sha256': 'b' * 64, 'production_assurance': 'not_established',
                   'items': [{'check': 'preserve-claim', 'status': 'satisfied', 'refs': ['E1'],
                              'explanation': 'Incorrect opinion preserved as a contradiction.', 'remediation': 'No change proposed.'}]}
        admitted = workflow_advisory.review(result, opinion)
        self.assertEqual(admitted['status'], 'contradictions')
        self.assertEqual(admitted['items'][0]['remediation_validation'], 'not_executed')
        self.assertEqual(result, before)
        with closing(sqlite3.connect(':memory:', isolation_level=None)) as db:
            store = type('Store', (), {'db': db})()
            workflow_advisory.record(store, admitted)
            workflow_advisory.record(store, admitted)
            self.assertEqual(db.execute('SELECT COUNT(*) FROM product_advisory').fetchone()[0], 1)
            with self.assertRaisesRegex(Blocked, 'advisory_record_changed'):
                workflow_advisory.record(store, dict(admitted, status='silently_changed'))
        opinion['items'][0]['refs'] = ['E99']
        with self.assertRaisesRegex(Blocked, 'citation_mismatch'):
            workflow_advisory.review(result, opinion)


class ActualEvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.acceptance = json.loads((ROOT / 'research/product-cycle1/acceptance/accepted.json').read_bytes())
        cls.job = cls.acceptance['packages']['book']['job']
        cls.report = json.loads((ROOT / f'runs/exports/{cls.job}.json').read_bytes())
        workflow = json.loads((ROOT / 'specifications/workflows/settlement-accepted.json').read_bytes())
        cls.plan = json.loads((ROOT / workflow['assertions']['path']).read_bytes())

    def test_edited_summary_is_rejected_even_when_its_receipt_digest_is_recomputed(self):
        report = deepcopy(self.report)
        report['artifact']['observation']['tools'][2]['observations'][0][1] += 1
        report['evidence_hash'] = sha256(json.dumps(report['artifact'], sort_keys=True).encode()).hexdigest()
        with self.assertRaisesRegex(Blocked, 'raw_measurements_mismatch'):
            workflow_evidence.checked(report, self.plan['packages']['book'])

    def test_compiler_success_is_separate_from_economic_comparison(self):
        broken = json.loads((ROOT / 'research/product-cycle1/acceptance/broken.json').read_bytes())
        self.assertEqual(broken['packages']['book']['status'], 'completed')
        self.assertEqual(broken['analysis']['status_counts']['violated'], 11)
        self.assertEqual(self.acceptance['analysis']['status_counts'], {'satisfied': 76})

    def test_qualified_solana_and_proof_readers_keep_field_semantics(self):
        runtime = json.loads((ROOT / 'research/product-cycle1/acceptance/runtime-readers.json').read_bytes())
        self.assertEqual(runtime['analysis']['status_counts'], {'satisfied': 25})
        checks = {row['id']: row for row in runtime['analysis']['checks']}
        self.assertEqual(checks['circuit-field-wrap']['left'], 1)
        self.assertIn('No integer range assertion', checks['circuit-field-wrap']['assumptions'])
        self.assertEqual(checks['solana-rollback-third-after']['left'], 10**9)

    def test_solana_cannot_use_summary_with_missing_raw_account(self):
        import verification_sources
        report = json.loads((ROOT / 'runs/exports/42e23e4a89814f6fbc321b6201fc855b.json').read_bytes())
        tool = next(item for item in report['artifact']['observation']['tools'] if item['tool'] == 'litesvm')
        tool['stdout'] = '\n'.join(tool['stdout'].split('\n')[1:])
        with self.assertRaises(ValueError):
            verification_sources.validate_qualified_tool('solana-system', tool, report['artifact']['observation'])


if __name__ == '__main__':
    unittest.main()
