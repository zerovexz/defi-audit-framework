"""Verify draft approval boundaries, fresh profile binding and raw runtime integrity."""
from contextlib import closing
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src'), str(ROOT / 'tools')]
import assessment
import assessment_workflow
from foundation import Blocked
from phase2 import Queue
import package_preparation as preparation
import verification
import workflow_evidence
import workflow_plan
import workflow_runtime
import specification_authoring


class PreparationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(dir=ROOT / 'runs')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        paths = [f'specifications/defensive-requirements-v{i}.json' for i in range(1, 8)] + [
            'specifications/assurance/phase24-scope-gaps.json',
            'specifications/interfaces/cycle2-reserve.json', 'specifications/preparations/cycle2-reserve.json',
            'assessments/cycle2-reserve/contracts/Reserve.sol', 'assessments/cycle2-reserve/checks/Observe.t.sol']
        for name in paths:
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes((ROOT / name).read_bytes())
        self.recipe_path = 'specifications/preparations/cycle2-reserve.json'

    def preview(self):
        pin = sha256((self.root / self.recipe_path).read_bytes()).hexdigest()
        return preparation.prepare(self.root, self.recipe_path, pin), pin

    def change_recipe(self, mutate):
        path = self.root / self.recipe_path
        value = json.loads(path.read_bytes())
        mutate(value)
        path.write_bytes(preparation.encoded(value))

    def test_preview_is_read_only_and_source_change_revokes_draft_write_pin(self):
        files = sorted(path.relative_to(self.root).as_posix() for path in self.root.rglob('*') if path.is_file())
        preview, pin = self.preview()
        self.assertEqual(preview['status'], 'ready_for_review')
        self.assertEqual(preview['specification_review'], 'human_review_required')
        self.assertEqual(files, sorted(path.relative_to(self.root).as_posix() for path in self.root.rglob('*') if path.is_file()))
        source = self.root / 'assessments/cycle2-reserve/contracts/Reserve.sol'
        source.write_bytes(source.read_bytes() + b'\n// changed after preview\n')
        with self.assertRaisesRegex(Blocked, 'exact_preparation_preview_pin_required'):
            preparation.prepare(self.root, self.recipe_path, pin, write=True, preview_pin=preview['preparation_sha256'])
        self.assertFalse((source.parent.parent / 'assessment.json').exists())

    def test_import_and_compiler_setting_failures_are_actionable(self):
        source = self.root / 'assessments/cycle2-reserve/contracts/Reserve.sol'
        source.write_bytes(source.read_bytes() + b'\nimport "library/Missing.sol";\n')
        self.change_recipe(lambda row: row['settings'].update(compiler='0.8.31'))
        preview, _ = self.preview()
        self.assertEqual(preview['status'], 'unsupported')
        issues = {row['code'] for row in preview['issues']}
        self.assertIn('import_not_in_approved_closure', issues)
        self.assertIn('profile_setting_not_supported', issues)

    def test_foundry_configuration_is_diagnosed_before_draft_publication(self):
        config = self.root / 'assessments/cycle2-reserve/foundry.toml'
        config.write_bytes(b'[profile.default]\nsolc="0.8.31"\noptimizer=true\n')
        preview, _ = self.preview()
        self.assertEqual(preview['status'], 'unsupported')
        self.assertIn('declared_compiler_not_supported', {row['code'] for row in preview['issues']})
        config.write_bytes(b'not valid TOML [\n')
        preview, _ = self.preview()
        self.assertIn('invalid_foundry_configuration', {row['code'] for row in preview['issues']})

    def test_recorder_order_is_separate_from_measurement_object_key_order(self):
        path = self.root / 'specifications/interfaces/cycle2-reserve.json'
        value = json.loads(path.read_bytes())
        original = value['recording_order'][:]
        self.assertNotEqual(original, sorted(original))
        preview, _ = self.preview()
        generated = preview['draft_files']['assessments/cycle2-reserve/recording-schema.json']
        self.assertEqual([row['property'] for row in generated['checks']],
                         [value['measurements'][name]['property'] for name in original])
        value['recording_order'] = original[:-1]
        path.write_bytes(preparation.encoded(value))
        self.change_recipe(lambda row: row['interface'].update(sha256=sha256(path.read_bytes()).hexdigest()))
        with self.assertRaisesRegex(Blocked, 'explicit_recorder_order_required'):
            self.preview()

    def test_units_and_recorder_order_require_explicit_consistent_specification(self):
        path = self.root / 'specifications/interfaces/cycle2-reserve.json'
        value = json.loads(path.read_bytes())
        value['measurements']['opening-cash']['unit'] = 'shares'
        path.write_bytes(preparation.encoded(value))
        self.change_recipe(lambda row: row['interface'].update(sha256=sha256(path.read_bytes()).hexdigest()))
        with self.assertRaisesRegex(Blocked, 'mixed_units'):
            self.preview()

    def test_existing_manifest_is_never_overwritten(self):
        target = self.root / 'assessments/cycle2-reserve/assessment.json'
        target.write_bytes(b'prior operator draft\n')
        preview, pin = self.preview()
        self.assertIn({'code': 'existing_draft_differs', 'path': 'assessments/cycle2-reserve/assessment.json'}, preview['issues'])
        with self.assertRaisesRegex(Blocked, 'preparation_incompatible'):
            preparation.prepare(self.root, self.recipe_path, pin, write=True, preview_pin=preview['preparation_sha256'])
        self.assertEqual(target.read_bytes(), b'prior operator draft\n')

    def test_accounting_authoring_uses_only_explicit_inputs(self):
        result = specification_authoring.create(ROOT, 'conservation', 'reserve-total', 'composition-accounting',
            'reserve-unit', ['cash', 'paid'], 90, '90 initial internal units.', 'No external token execution.')
        self.assertEqual(result['check']['assert']['right'], {'value': 90, 'unit': 'reserve-unit'})
        self.assertEqual(result['expected_value_origin'], 'explicit_operator_input')
        with self.assertRaisesRegex(Blocked, 'explicit_conservation_total_required'):
            specification_authoring.create(ROOT, 'conservation', 'reserve-total', 'composition-accounting',
                'reserve-unit', ['cash', 'paid'], None, 'Fixed internal units.', 'One scenario.')
        with self.assertRaisesRegex(Blocked, 'invalid_accounting_template_inputs'):
            specification_authoring.create(ROOT, 'partition', 'tautology', 'composition-accounting',
                'reserve-unit', ['cash', 'cash'], None, 'Fixed internal units.', 'One scenario.')


class RuntimeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inputs = json.loads((ROOT / 'research/product-cycle2/inputs.json').read_bytes())['inputs']

    def evidence(self, name, alias='package'):
        result = json.loads((ROOT / f'research/product-cycle2/acceptance/{name}.json').read_bytes())
        report = json.loads((ROOT / f"runs/exports/{result['packages'][alias]['job']}.json").read_bytes())
        binding = self.inputs[name]['workflow']
        plan = workflow_plan.read(ROOT, binding['path'], binding['sha256'])
        return result, report, plan

    def repin(self, report):
        report['evidence_hash'] = sha256(json.dumps(report['artifact'], sort_keys=True).encode()).hexdigest()

    def test_original_outputs_support_distinct_success_and_failed_claim_controls(self):
        for name, counts in [('cycle2-reserve', {'satisfied': 16}), ('cycle2-vyper', {'satisfied': 22}),
                             ('cycle2-vyper-opposed', {'satisfied': 16, 'violated': 6}), ('cycle2-solana', {'satisfied': 18})]:
            with self.subTest(name=name):
                result, report, plan = self.evidence(name)
                self.assertEqual(result['analysis']['status_counts'], counts)
                checked = workflow_evidence.checked(report, plan['assertions']['packages']['package'],
                                                    plan['packages']['package']['scope'], root=ROOT)
                self.assertEqual(checked, report)

    def test_vyper_summary_and_compiler_abi_tampering_are_rejected(self):
        _, original, plan = self.evidence('cycle2-vyper')
        for change in ('summary', 'abi'):
            with self.subTest(change=change):
                report = deepcopy(original)
                tool = next(row for row in report['artifact']['observation']['tools'] if row['tool'] == 'vyper-admitted')
                if change == 'summary':
                    tool['observations'][0]['value'] += 1
                else:
                    compiler = tool['outcomes'][0]
                    data = json.loads(compiler['stdout'])
                    contract, = data['contracts']['Custody.vy'].values()
                    contract['abi'][0]['stateMutability'] = 'payable'
                    compiler['stdout'] = json.dumps(data)
                self.repin(report)
                with self.assertRaisesRegex(Blocked, 'raw_model_measurements_mismatch'):
                    workflow_evidence.checked(report, plan['assertions']['packages']['package'], root=ROOT)

    def test_native_summary_tampering_cannot_pass_recomputed_receipt(self):
        _, report, plan = self.evidence('cycle2-native-pair', 'go')
        tool = next(row for row in report['artifact']['observation']['tools'] if row['tool'] == 'native-admitted')
        tool['checks'][0]['observed']['go'][1][0] += 1
        self.repin(report)
        with self.assertRaisesRegex(Blocked, 'raw_model_measurements_mismatch'):
            workflow_evidence.checked(report, plan['assertions']['packages']['go'], root=ROOT)

    def test_native_aliases_share_one_job_and_resume_does_not_duplicate_schedule(self):
        binding = self.inputs['cycle2-native-pair']['workflow']
        with tempfile.TemporaryDirectory(dir=ROOT / 'runs') as folder:
            queue = Queue(Path(folder) / 'queue.sqlite3')
            with closing(queue.db):
                identity = assessment_workflow.start(ROOT, queue, binding['path'], binding['sha256'], assessment.attach_scope)
                for _ in range(2):
                    calls = []
                    assessment_workflow.execute(ROOT, queue, identity, lambda q, r, job: calls.append(job), assessment.attach_scope)
                    self.assertEqual(len(calls), 1)
                jobs = queue.db.execute('SELECT id,kind FROM task').fetchall()
                self.assertEqual(len(jobs), 1)
                self.assertEqual(jobs[0]['kind'], 'vault-models')
                self.assertEqual(queue.db.execute('SELECT COUNT(DISTINCT job) FROM product_workflow_binding').fetchone()[0], 1)

    def test_formal_reader_does_not_create_unqualified_execution_support(self):
        with self.assertRaisesRegex(Blocked, 'execution_profile_not_supported'):
            workflow_runtime.prepare(ROOT, {'route': 'formal'}, {'mode': 'execute', 'profile': 'arbitrary'})

    def test_original_cycle1_multienvironment_evidence_remains_readable(self):
        workflow = json.loads((ROOT / 'specifications/workflows/multi-environment.json').read_bytes())
        assertions = json.loads((ROOT / workflow['assertions']['path']).read_bytes())
        for alias, package in assertions['packages'].items():
            if package['route'] not in ('vyper', 'native-go', 'native-rust'):
                continue
            job = workflow['packages'][alias]['job']
            report = json.loads((ROOT / f'runs/exports/{job}.json').read_bytes())
            workflow_evidence.checked(report, package, root=ROOT)
            self.assertEqual(verification.values(report, package)[0], 'available')


if __name__ == '__main__':
    unittest.main()
