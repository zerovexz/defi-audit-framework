"""Approval, source attribution and full-state evidence boundaries."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/'src'),str(ROOT/'references')]
from foundation import Blocked
import complete_state
import integrated_assessment as integrated
import integrated_financial as reference


class CompleteStateBoundaries(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        result = json.loads((ROOT/'research/integrated-assessment-v1/cases/n103/result.json').read_bytes())
        export = json.loads((ROOT/result['evidence'][0]['path']).read_bytes())
        cls.tool = next(r for r in export['artifact']['observation']['tools'] if r['tool'] == 'forge-package')
        cls.reference = json.loads((ROOT/'research/integrated-assessment-v1/families/weighted/reference.json').read_bytes())

    def alter(self, change):
        tool = deepcopy(self.tool)
        data = json.loads(tool['stdout'])
        suite, = data.values()
        records = suite['test_results']['test_RecordObservations()']['logs']
        change(records)
        tool['stdout'] = json.dumps(data)
        return tool

    def test_real_source_discrepancy_retained_despite_satisfied_scalar(self):
        grade = complete_state.grade(self.tool,self.reference)
        self.assertEqual(grade['status'],'source_discrepancy')
        self.assertGreater(grade['state_field_comparisons'],1900)
        self.assertTrue(grade['differences'])

    def test_changed_call_is_observer_failure_not_source_detection(self):
        def change(rows):
            row = next(r for r in rows if r['topics'] == [complete_state.CALL])
            data = bytearray.fromhex(row['data'][2:])
            data[63] ^= 1
            row['data'] = '0x'+data.hex()
        with self.assertRaisesRegex(Blocked,'observer_input'):
            complete_state.grade(self.alter(change),self.reference)

    def test_missing_and_duplicated_state_frames_block_attribution(self):
        for duplicate in (False,True):
            def change(rows):
                i = next(i for i,r in enumerate(rows) if r['topics'] == [complete_state.FRAME])
                rows.insert(i,deepcopy(rows[i])) if duplicate else rows.pop(i)
            with self.subTest(duplicate=duplicate), self.assertRaises(Blocked):
                complete_state.grade(self.alter(change),self.reference)

    def test_second_emitter_cannot_forge_state_stream(self):
        def change(rows):
            row = next(r for r in rows if r['topics'] == [complete_state.FRAME])
            row['address'] = '0x'+'42'*20
        with self.assertRaisesRegex(Blocked,'ambiguous'):
            complete_state.grade(self.alter(change),self.reference)

    def test_rejected_action_cannot_mutate_state_in_reference(self):
        ref = deepcopy(self.reference)
        rejected = next(r for r in ref['actions'] if not r['accepted'])
        rejected['after'][0] += 1
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            raw = json.dumps(ref).encode()
            (root/'reference.json').write_bytes(raw)
            with self.assertRaisesRegex(Blocked,'inconsistent'):
                complete_state.read(root,'reference.json',sha256(raw).hexdigest())


class IntegratedApproval(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        recipe = 'specifications/preparations/integrated-n140.json'
        paths = [recipe,'specifications/interfaces/integrated-n140.json',
                 'research/integrated-assessment-v1/families/weighted/reference.json']
        for path in (ROOT/'specifications').glob('defensive-requirements-v*.json'):
            paths.append(path.relative_to(ROOT).as_posix())
        paths.append('specifications/assurance/phase24-scope-gaps.json')
        for path in paths:
            target = self.root/path
            target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(ROOT/path,target)
        shutil.copytree(ROOT/'assessments/integrated-n140',self.root/'assessments/integrated-n140')
        self.recipe = recipe
        self.pin = sha256((self.root/recipe).read_bytes()).hexdigest()

    def test_preview_is_passive_and_has_explicit_method_gaps(self):
        preview = integrated.preview(self.root,self.recipe,self.pin)
        self.assertFalse((self.root/'runs').exists())
        self.assertEqual(preview['requirements'][0]['basis'],'explicit_supplied_assertion_interface')
        methods = {r['method']:r for r in preview['methods']}
        self.assertEqual(methods['symbolic_verification']['status'],'not_selected')
        self.assertEqual(methods['complete_state_comparison']['status'],'specification_required')
        self.assertFalse(preview['execution_performed'])

    def test_source_change_after_preview_prevents_queue_creation(self):
        preview = integrated.preview(self.root,self.recipe,self.pin)
        source = self.root/'assessments/integrated-n140/contracts/Book.sol'
        source.write_bytes(source.read_bytes()+b'\n// changed after preview\n')
        with patch('phase2.Queue',side_effect=AssertionError('queue must not start')):
            with self.assertRaisesRegex(Blocked,'exact_preview_approval'):
                integrated.execute(self.root,self.recipe,self.pin,preview['approval_sha256'])

    def test_unpinned_or_replaced_reference_is_rejected(self):
        path = 'research/integrated-assessment-v1/families/weighted/reference.json'
        with self.assertRaises(Blocked):
            integrated.preview(self.root,self.recipe,self.pin,path,None)
        with self.assertRaisesRegex(Blocked,'reference_changed'):
            integrated.preview(self.root,self.recipe,self.pin,path,'0'*64)


class RouteProvenance(unittest.TestCase):
    def test_existing_solidity_approval_digest_retained(self):
        path = 'specifications/preparations/integrated-n140.json'
        reference_path = 'research/integrated-assessment-v1/families/weighted/reference.json'
        original = json.loads((ROOT/'research/integrated-assessment-v1/cases/n140/preview.json').read_bytes())
        result = integrated.preview(ROOT, path, sha256((ROOT/path).read_bytes()).hexdigest(),
                                    reference_path, sha256((ROOT/reference_path).read_bytes()).hexdigest())
        self.assertEqual(result['approval_sha256'], original['approval_sha256'])

    def test_previews_and_observations_use_the_selected_qualified_route(self):
        for suffix, runtime, tool in [('vyper', 'vyper0.4.3', 'vyper-admitted'),
                                      ('native-go', 'fixed-go-rust-processors', 'native-admitted'),
                                      ('native-rust', 'fixed-go-rust-processors', 'native-admitted'),
                                      ('solana', 'litesvm0.15.2', 'litesvm')]:
            with self.subTest(suffix=suffix):
                path = f'specifications/preparations/cycle2-{suffix}.json'
                pin = sha256((ROOT/path).read_bytes()).hexdigest()
                preview = integrated.preview(ROOT, path, pin)
                methods = {method['method']: method for method in preview['methods']}
                self.assertIn(runtime, methods['concrete_execution']['dependencies'])
                self.assertNotIn('solc0.8.30', methods['concrete_execution']['dependencies'])
                self.assertFalse(preview['execution_performed'])
                self.assertEqual(preview['provider_calls'], 0)
                check = dict(id='scalar', status='unsupported', assumptions='Reviewed scope.')
                observation = integrated.typed_observation('package', 'test-job', preview['preparation']['route'],
                                                          check, False, {'path': 'test', 'sha256': '0'*64})
                self.assertEqual(observation['status'], 'unsupported')
                self.assertIn(f'{tool}:test-job', observation['dependencies'])
                self.assertFalse(observation['source_bound'])
                with self.assertRaisesRegex(Blocked, 'complete_state_requires_solidity'):
                    integrated.preview(ROOT, path, pin, 'state.json', '0'*64)


    def test_exact_requirements_controls_and_unsupported_dispositions(self):
        def row(ident, requirement, *, purpose='assessment', status='satisfied'):
            return dict(id=ident, requirement=requirement, purpose=purpose, status=status, package='package',
                        assumptions='Reviewed assumptions.', limit='Reviewed finite scope.',
                        reason='Required runtime unavailable.', left=6, right=6, unit='unit')
        checks = [row('total', 'composition-accounting'),
                  row('cash-total', 'constant-product-multiuser'),
                  row('calibration', 'composition-accounting', purpose='recorder_control', status='violated'),
                  row('guard-false', 'composition-accounting', status='not_applicable'),
                  row('missing', 'composition-accounting', status='unsupported')]
        observations, questions = integrated.assessment_records(
            'package', {'job': 'job', 'route': 'solidity', 'artifact_verified': True}, checks,
            {'path': 'export.json', 'sha256': '0'*64})
        self.assertEqual([q['requirement'] for q in questions],
                         ['composition-accounting', 'constant-product-multiuser', 'composition-accounting'])
        self.assertEqual([item['status'] for item in observations], ['pass', 'pass', 'unsupported'])
        self.assertEqual(questions[-1]['unsupported'], ['Required runtime unavailable.'])
        summary = integrated.assessment_reconciliation.reconcile(observations, questions)
        self.assertEqual(summary['confirmed_discrepancies'], [])


class FinancialBoundaries(unittest.TestCase):
    def test_two_unhealthy_accounts_compete_for_one_insurance_balance(self):
        s = reference.INITIAL['perp'].copy()
        _,s = reference.transition('perp',s,[3,0,70,0])
        _,first = reference.transition('perp',s,[0,2,0,0])
        _,second = reference.transition('perp',first,[1,2,0,0])
        self.assertEqual(first[3],0)
        self.assertEqual(first[4],15)
        self.assertEqual(second[5],80)
        self.assertEqual(second[12],1175)

    def test_nested_repayment_failure_rolls_back_both_books(self):
        s = reference.INITIAL['flash'].copy()
        for mode in (1,2,3):
            accepted,after = reference.transition('flash',s,[0,3,101,mode])
            self.assertFalse(accepted)
            self.assertEqual(after,s)
        accepted,after = reference.transition('flash',s,[0,3,101,0])
        self.assertTrue(accepted)
        self.assertEqual(after[3:5],[502,401])
        self.assertEqual(after[13:16],[0,0,1])

    def test_oracle_outage_preserves_repayment_and_future_feed_rejection(self):
        s = reference.INITIAL['oracle'].copy()
        _,s = reference.transition('oracle',s,[0,2,20,0])
        _,s = reference.transition('oracle',s,[3,0,111,0])
        _,s = reference.transition('oracle',s,[3,1,200,244])
        accepted,_ = reference.transition('oracle',s,[0,2,1,0])
        self.assertFalse(accepted)
        accepted,s = reference.transition('oracle',s,[0,4,1,0])
        self.assertTrue(accepted)
        self.assertEqual(s[6],19)


if __name__ == '__main__':
    unittest.main()
